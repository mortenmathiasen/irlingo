#!/usr/bin/env python3
"""Convert SmartIR code files to irlingo remotes.

SmartIR (https://github.com/smartHomeHub/SmartIR, MIT license) stores, for
each device, the codes its remote sends, recorded with one kind of IR blaster:
for an air conditioner one code for every combination of mode, fan speed,
temperature and swing, for a TV, fan or light one per command. This script
decodes the codes (Broadlink's Base64, Hex and Pronto, ESPHome's and LOOKin's
raw timings) and derives an irlingo remote from them with ir2irlingo, as
recording a remote in Home Assistant does:

- an air conditioner becomes a remote with the features power (when the file
  has an off code), mode, temperature, fan and swing, its codes built from
  the protocol ir2irlingo finds, so the climate entity sends any setting;
  codes no template explains are kept whole as overrides (the report counts
  them), and a few odd ones (at most 5 %), recordings with bits wrong or cut
  short, are left out as glitches, their settings built from the protocol;
- other devices become a remote with a key per command, e.g. KEY_VOLUMEUP, a
  TV's sources (HDMI1) and a fan's speeds (LOW, FORWARD_HIGH).

A remote is written only when it sends every code of the file as SmartIR
recorded it (within ir2irlingo's tolerance); otherwise the file is reported
with the reason. Files of Xiaomi's controller (a compressed format of its
own), of MQTT and of radio remotes are reported as not convertible. An air
conditioner's on code, sent before a setting when it is off, becomes an
override of power ON with its power bits when the settings' codes lack them,
and is left out when it is a frame of its own; the description says so. An
air conditioner in Fahrenheit gets "temperatureunit": "F". With --known, a
remote sending the codes of one of irlingo's, or of another converted one, is
left out as a duplicate.

Usage: smartir2irlingo.py [-o DIR] [--report FILE] [-j JOBS] [--known DIR] PATH...
  PATH  SmartIR code files (codes/<platform>/<number>.json) or directories
        of them; the platform is the file's directory name
  -o    where to write the remotes, as <manufacturer>/<model>.json (default .)
"""

from __future__ import annotations

import argparse
import base64
from concurrent.futures import ProcessPoolExecutor
import functools
import json
from pathlib import Path
import re
import sys
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import ir2irlingo  # noqa: E402
import irlingo_net  # noqa: E402

PLATFORMS = ("climate", "media_player", "fan", "light")
# irlingo's remotes, whose carriers a converted remote of the same
# manufacturer takes, since SmartIR's Broadlink codes have none
REMOTES = HERE.parent / "conf" / "remotes"
# Broadlink measures in units of 269/8192 ms
BROADLINK_UNIT = 269 / 8.192
# The pause SmartIR's list of packets gets between them, µs
PACKET_GAP = 100000
FREQUENCY = 38000
# The marks and spaces irlingo sends in a code at most (the kernel's limit)
MAX_DURATIONS = 1024
# A run of more files reports its progress every this many
PROGRESS = 25
# ir2irlingo's tolerance for durations of the same symbol
TOLERANCE = 0.2
# The power value of a file's on code while deriving, which then becomes an
# override of power ON (power_on_override)
POWER_ON = "TURN_ON"
# Codes the remote's features cannot build, at most this share of them, are
# recordings with bits wrong or cut short: left out, as glitches, their
# settings built from the features as the protocol has them
ODD_SHARE = 0.05
# A space at least this long (µs) after the first mark is no header's
NOISE_GAP = 20000
DUTYCYCLE = 0.5
MODES = {
    "heat": "HEAT",
    "cool": "COOL",
    "cold": "COOL",
    "dry": "DRY",
    "fan_only": "FAN",
    "heat_cool": "AUTO",
    "auto": "AUTO",
}
MEDIA_KEYS = {
    "on": "ON",
    "off": "OFF",
    "volumeUp": "KEY_VOLUMEUP",
    "volumeDown": "KEY_VOLUMEDOWN",
    "mute": "KEY_MUTE",
    "nextChannel": "KEY_CHANNELUP",
    "previousChannel": "KEY_CHANNELDOWN",
    "NavUp": "KEY_UP",
    "NavDown": "KEY_DOWN",
    "NavLeft": "KEY_LEFT",
    "NavRight": "KEY_RIGHT",
    "Enter": "KEY_OK",
    "Return": "KEY_BACK",
}
LIGHT_KEYS = {"on": "ON", "off": "OFF"}


class ConvertError(Exception):
    """A file that cannot be converted, with the reason."""


# --------------------------------------------------------------- decoding


def broadlink(packet: bytes) -> list[int]:
    """A Broadlink IR packet's durations, µs: 0x26, repeats, length, then
    units of 269/8192 ms, a 0 before a two-byte (big-endian) one."""
    if len(packet) < 4:
        raise ConvertError("a Broadlink code too short to be one")
    if packet[0] != 0x26:
        raise ConvertError(f"not an infrared code (Broadlink type 0x{packet[0]:02x}, e.g. a radio remote's)")
    data = packet[4 : 4 + (packet[2] | packet[3] << 8)]
    units, i = [], 0
    while i < len(data):
        value = data[i]
        i += 1
        if value == 0:
            if i + 1 >= len(data):
                break
            value = data[i] << 8 | data[i + 1]
            i += 2
        units.append(round(value * BROADLINK_UNIT))
    return units


def pronto(text: str) -> tuple[list[int], int]:
    """A learned Pronto code's durations, µs, and its carrier, Hz."""
    words = [int(word, 16) for word in text.split()]
    if len(words) < 4 or words[0] != 0 or not words[1]:
        raise ConvertError("not a learned Pronto code")
    frequency = 1_000_000 / (words[1] * 0.241246)
    period = 1_000_000 / frequency
    pairs = 2 * (words[2] + words[3])
    return [round(word * period) for word in words[4 : 4 + pairs]], round(frequency)


def timings(text: str) -> list[int]:
    """Raw timings, e.g. "[9000, -4500, 560]" (ESPHome) or "9000 -4500 560"
    (LOOKin), as durations."""
    return [abs(int(value)) for value in re.findall(r"-?\d+", text)]


def lenient_base64(text: str) -> bytes:
    """Base64 as SmartIR's files have it: some codes have characters after
    their padding, too much padding or none. A Broadlink packet gives its own
    length, so what is left of the characters of the alphabet is enough."""
    letters = re.sub(r"[^A-Za-z0-9+/]", "", text.split("=")[0])
    if len(letters) % 4 == 1:
        letters = letters[:-1]
    return base64.b64decode(letters + "=" * (-len(letters) % 4), validate=True)


def decode(value: Any, controller: str, encoding: str) -> tuple[list[int], int | None]:
    """The durations of a SmartIR command, mark first, without a trailing gap,
    and its carrier when the encoding has one. A list of packets is sent one
    after the other."""
    if isinstance(value, list):
        if not value:
            raise ConvertError("an empty list of packets")
        durations: list[int] = []
        frequency = None
        for packet in value:
            part, frequency = decode(packet, controller, encoding)
            if durations:
                durations.append(PACKET_GAP)
            durations += part
        return durations, frequency
    if not isinstance(value, str) or not value.strip():
        raise ConvertError("a command without a code")
    frequency = None
    try:
        if controller == "Broadlink" and encoding == "Base64":
            durations = broadlink(lenient_base64(value))
        elif controller == "Broadlink" and encoding == "Hex":
            durations = broadlink(bytes.fromhex(value))
        elif encoding == "Pronto":
            durations, frequency = pronto(value)
        elif controller in ("ESPHome", "LOOKin") and encoding == "Raw":
            durations = timings(value)
        else:
            raise ConvertError(f"codes of {controller} ({encoding}) cannot be decoded")
    except (ValueError, IndexError) as err:
        raise ConvertError(f"a code cannot be decoded: {err}") from None
    # Without its trailing gap: a code ends with a mark
    if len(durations) % 2 == 0:
        durations = durations[:-1]
    if len(durations) < 3:
        raise ConvertError("a code too short to be one")
    return durations, frequency


def snapper(codes: list[list[int]], gap: float = 0.2) -> dict[tuple[int, int], int]:
    """Durations to their cluster's median, marks (even positions) and spaces
    apart: Broadlink's units make one duration of a code 525, 558 or 591 µs,
    which ir2irlingo would take for different symbols. Sorted durations are
    split into clusters where the next is more than gap larger."""
    table: dict[tuple[int, int], int] = {}
    for kind in (0, 1):
        weights: dict[int, int] = {}
        for code in codes:
            for d in code[kind::2]:
                weights[d] = weights.get(d, 0) + 1
        groups: list[list[int]] = []
        for value in sorted(weights):
            if groups and value <= groups[-1][-1] * (1 + gap):
                groups[-1].append(value)
            else:
                groups.append([value])
        for group in groups:
            expanded = [d for d in group for _ in range(weights[d])]
            median = expanded[len(expanded) // 2]
            for d in group:
                table[kind, d] = median
    return table


def snapped(codes: list[list[int]]) -> list[list[int]]:
    table = snapper(codes)
    return [[table[i % 2, d] for i, d in enumerate(code)] for code in codes]


@functools.cache
def carriers() -> dict[tuple[str, bool], int]:
    """The carrier most of irlingo's remotes of each manufacturer (its
    folder) have, more than half of them, its air conditioners (hvac_) and its
    other remotes apart."""
    found: dict[tuple[str, bool], list[int]] = {}
    for path in REMOTES.glob("*/*.json"):
        if path.name == "index.json":
            continue
        try:
            frequency = json.loads(path.read_text()).get("frequency")
        except (OSError, ValueError):
            continue
        if isinstance(frequency, int):
            found.setdefault((path.parent.name, path.stem.startswith("hvac_")), []).append(frequency)
    majority = {}
    for kind, frequencies in found.items():
        most = max(set(frequencies), key=frequencies.count)
        if frequencies.count(most) * 2 > len(frequencies):
            majority[kind] = most
    return majority


def carrier_of(manufacturer: str, climate: bool) -> int:
    """The carrier for a remote of the manufacturer: that of irlingo's remotes
    of it of the same kind, e.g. 36.7 kHz for Panasonic's air conditioners,
    else 38 kHz."""
    return carriers().get((manufacturer, climate), FREQUENCY)


# --------------------------------------------------------------- naming


def slug(text: str) -> str:
    """A folder or file name: lower case, words joined by _, e.g. mitsubishi_electric."""
    return "_".join(re.findall(r"[a-z0-9]+", text.lower().replace("+", " plus "))) or "unknown"


def key_name(text: str) -> str:
    """A key's name: upper case, words joined by _, e.g. HDMI_1."""
    words = re.findall(r"[A-Za-z0-9]+", text.replace("+", " plus "))
    return "_".join(word.upper() for word in words) or "KEY"


def describe(data: dict[str, Any], source: str) -> str:
    models = ", ".join(str(model).strip() for model in data.get("supportedModels", []) if str(model).strip())
    manufacturer = str(data.get("manufacturer", "")).strip() or "Unknown"
    what = f"{manufacturer} {models}".strip()
    text = f"{what}. Converted from SmartIR's {source} (MIT license, github.com/smartHomeHub/SmartIR)"
    return text


def _has_on_code(data: dict[str, Any]) -> bool:
    commands = data.get("commands")
    return isinstance(commands, dict) and commands.get("on") not in (None, "", [], [""])


# --------------------------------------------------------------- climate


def climate_captures(data: dict[str, Any]) -> list[dict[str, Any]]:
    """The captures of an air conditioner's file, one per state, off last;
    order_climate puts them in the order ir2irlingo needs once decoded."""
    commands = data.get("commands")
    if not isinstance(commands, dict):
        raise ConvertError("no commands")
    swings = [str(s) for s in data.get("swingModes") or []]
    modes = [m for m, v in commands.items() if m not in ("on", "off") and isinstance(v, dict)]
    names = {m: MODES.get(m, key_name(m)) for m in modes}
    if "heat_cool" in names and "auto" in names:
        # Both: Home Assistant's heat_cool and auto, which the climate entity tells apart
        names["heat_cool"] = "HEAT_COOL"
    if len(set(names.values())) != len(names):
        raise ConvertError(f"modes of the same name: {', '.join(modes)}")
    keys = ["mode", "temperature", "fan"] + (["swing"] if swings else [])
    power = "off" in commands and commands["off"] not in (None, "", [])
    on = _has_on_code(data)
    captures = []
    seen = set()
    for mode in modes:
        for fan, node in commands[mode].items():
            leaves = [(None, node)] if not swings else list(node.items()) if isinstance(node, dict) else []
            for swing, by_temperature in leaves:
                if not isinstance(by_temperature, dict):
                    continue
                for temperature, code in by_temperature.items():
                    if code in (None, "", []) or code == [""]:
                        continue
                    try:
                        number = float(temperature)
                    except ValueError:
                        continue
                    state = (names[mode], _temperature(number), key_name(fan)) + ((key_name(swing),) if swings else ())
                    if state in seen:
                        raise ConvertError(f"settings of the same name: {state}")
                    seen.add(state)
                    features = dict(zip(keys, state, strict=True))
                    if power:
                        features = {"power": "ON", **features}
                    captures.append({"features": features, "code": code, "where": _where(features)})
    if not captures:
        raise ConvertError("no codes of settings")
    if power:
        captures.append({"features": {"power": "OFF"}, "code": commands["off"], "where": "off"})
    if power and on:
        # Usually the off code with its power bits set: power_on_override()
        # makes them an override of power ON
        captures.append({"features": {"power": POWER_ON}, "code": commands["on"], "where": "on"})
    return captures


def fahrenheit(captures: list[dict[str, Any]]) -> bool:
    """Whether the temperatures are in Fahrenheit: above 40, as no air
    conditioner is set to 40 °C."""
    return any(float(c["features"]["temperature"]) > 40 for c in captures if "temperature" in c["features"])


def order_climate(captures: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """The captures in the order ir2irlingo needs, and how many were left out
    as glitches. A code a few durations longer or shorter than the common
    lengths, and rare, was recorded with an edge lost or added: left out, its
    state gets the code of the protocol. The first capture is the base state
    (heating at 22 °C, or the nearest that has a code of a common length and a
    capture for every value differing from it in that setting only), then
    the states differing from it in one setting, then the others; off, with
    the base state's other settings, last."""
    off = [c for c in captures if c["features"].get("power") in ("OFF", POWER_ON)]
    states = [c for c in captures if c["features"].get("power") not in ("OFF", POWER_ON)]
    counts: dict[int, int] = {}
    for c in states:
        counts[len(c["durations"])] = counts.get(len(c["durations"]), 0) + 1
    common = {n for n, k in counts.items() if k >= max(3, len(states) * 0.05)}
    glitch = [
        c
        for c in states
        if len(c["durations"]) not in common and any(abs(len(c["durations"]) - n) <= 4 for n in common)
    ]
    clean = [c for c in states if c not in glitch]
    if not clean:
        raise ConvertError("no code of a common length")
    settings = [n for n in clean[0]["features"] if n != "power"]

    def state(capture: dict[str, Any]) -> tuple[str, ...]:
        return tuple(capture["features"][n] for n in settings)

    middle = 72 if fahrenheit(clean) else 22

    def preference(st: tuple[str, ...]) -> tuple:
        mode = st[settings.index("mode")]
        temperature = float(st[settings.index("temperature")])
        return (mode != "HEAT", mode, abs(temperature - middle), temperature, st)

    def ordered_group(group: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """A group of codes of one length, its base first: ir2irlingo derives
        each length's features from its first code and the codes differing
        from it in one setting. The base is the preferred state for which
        every value of every setting in the group has such a code."""
        by_state = {state(c): c for c in group}
        values = {n: list(dict.fromkeys(st[i] for st in by_state)) for i, n in enumerate(settings)}

        def complete(base: tuple[str, ...]) -> bool:
            return all(
                (*base[:i], value, *base[i + 1 :]) in by_state
                for i, name in enumerate(settings)
                for value in values[name]
            )

        candidates = sorted(by_state, key=preference)
        base = next((st for st in candidates if complete(st)), candidates[0])
        return sorted(group, key=lambda c: (sum(a != b for a, b in zip(state(c), base, strict=True)), c["where"]))

    # ir2irlingo derives each structure of code (its symbols, not only its
    # length) from its first code: the base must be one of the main structure
    by_structure: dict[str, list[dict[str, Any]]] = {}
    for c, key in zip(clean, structures(clean), strict=True):
        by_structure.setdefault(key, []).append(c)
    groups = sorted(by_structure.values(), key=len, reverse=True)
    ordered = [c for group in groups for c in ordered_group(group)]
    base = state(ordered[0])
    for c in off:
        if c["features"]["power"] == POWER_ON and (closest := _closest(c, ordered)) is not None:
            # The on code differs from the setting closest to it in its power bits
            c["closest"] = dict(closest["features"])
        c["features"] = {"power": c["features"]["power"], **dict(zip(settings, base, strict=True))}
    return ordered + off, len(glitch)


def structures(captures: list[dict[str, Any]]) -> list[str]:
    """The structure of each capture's code as ir2irlingo sees it: its
    symbols, header and separators, which bits aside."""
    try:
        _, codes = ir2irlingo.derive_symbols(captures, TOLERANCE)
    except ir2irlingo.Ir2IrlingoError as err:
        raise ConvertError(str(err).split("\n")[0]) from None
    return [ir2irlingo._structure(ir2irlingo.add_separators(code)) for code in codes]  # noqa: SLF001


def _closest(capture: dict[str, Any], others: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The other capture of the same length whose durations differ least from
    this one's (by more than a third), or None."""

    same = [o for o in others if len(o["durations"]) == len(capture["durations"])]
    return min(same, key=lambda other: _differences(capture, other)) if same else None


def _differences(capture: dict[str, Any], other: dict[str, Any]) -> int:
    """How many durations of two codes of the same length differ by more than a third."""
    pairs = zip(capture["durations"], other["durations"], strict=True)
    return sum(abs(a - b) > max(a, b) / 3 for a, b in pairs)


def whole_captures(remote: dict[str, Any], captures: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The codes the remote keeps whole rather than building them from its
    features, as ir2irlingo writes codes it cannot explain: those of variants
    (templates of their own) that build only one or two of the codes, and
    those an override names a value of every setting for."""
    encoder = irlingo_net.integration_module("encoder")
    loaded = encoder.Remote(remote, "converted")
    settings = set(remote.get("features", {})) - {"power"}
    by_variant: dict[int, list[dict[str, Any]]] = {}
    whole = []
    for capture in captures:
        requested = dict(capture["features"])
        definition = loaded._select_definition(requested)  # noqa: SLF001
        if definition is not remote:
            by_variant.setdefault(id(definition), []).append(capture)
        named = {n for n in settings if n in requested}
        if named and any(
            named <= set(o.get("when", {})) and all(requested.get(n) == v for n, v in o["when"].items())
            for o in definition.get("overrides", [])
        ):
            whole.append(capture)
    whole_ids = {id(c) for c in whole}
    whole += [c for g in by_variant.values() if len(g) <= 2 for c in g if id(c) not in whole_ids]
    return whole


def power_on_override(remote: dict[str, Any], on: dict[str, Any], captures: list[dict[str, Any]]) -> int | None:
    """Make the file's on code, power TURN_ON while deriving, an override of
    power ON: the symbols where its code differs from the code of the setting
    closest to it (order_climate found it), so every
    code with power ON switches the unit on, in one code; the remote's
    checksums are computed after it. Usually the codes of the settings have
    those bits already, and the on code adds nothing: then there is no
    override. Returns how many symbols the override sets (0 for none), or None
    when the on code is a frame of its own (a variant), which is left out; the
    description says so."""
    encoder = irlingo_net.integration_module("encoder")
    loaded = encoder.Remote(remote, "converted")
    turn_on, setting = dict(on["features"]), on.get("closest")
    count = None
    if (
        setting is not None
        and loaded._select_definition(turn_on) is remote  # noqa: SLF001
        and loaded._select_definition(setting) is remote  # noqa: SLF001
    ):
        # Both codes as recorded (derive() checked them): they differ in the power bits
        on_code, _ = loaded._featured_code(turn_on, False)  # noqa: SLF001
        setting_code, _ = loaded._featured_code(setting, False)  # noqa: SLF001
        code = "".join(a if a != b else " " for a, b in zip(on_code, setting_code, strict=True)).rstrip()
        count = sum(ch not in " -" for ch in code)
        override = {"when": {"power": "ON"}, "code": code}
        with_override = encoder.Remote({**remote, "overrides": [*remote.get("overrides", []), override]}, "on")
        if count and any(
            with_override.encode(dict(c["features"])) != loaded.encode(dict(c["features"]))
            for c in captures
            if c["features"].get("power") == "ON"
        ):
            remote.setdefault("overrides", []).append(override)
        else:
            count = 0
    remote["features"]["power"].pop(POWER_ON, None)
    remote["overrides"] = [o for o in remote.get("overrides", []) if o.get("when", {}).get("power") != POWER_ON]
    remote["variants"] = [v for v in remote.get("variants", []) if v.get("when", {}).get("power") != POWER_ON]
    for key in ("overrides", "variants"):
        if not remote[key]:
            del remote[key]
    # The recorded codes the override changes are no longer the remote's
    changed = encoder.Remote(remote, "converted")
    remote["tests"] = [
        t
        for t in remote.get("tests", [])
        if t.get("features", {}).get("power") != POWER_ON and changed.encode(t["features"]) == t["outcome"]
    ]
    if not remote["tests"]:
        del remote["tests"]
    if count == 0:
        note = ""  # the settings' codes switch it on as the on code does
    elif count:
        note = (
            ". SmartIR sends an on code before a setting when the unit is off; here every code with power ON"
            f" has the on code's power bits ({count} symbols, an override), untested on the unit"
        )
    else:
        note = (
            ". SmartIR sends an on code before a setting when the unit is off; this remote has no such code,"
            " so if a setting does not switch the unit on, switch it on with its own remote first"
        )
    remote["description"] += note
    return count


def builds(remote: dict[str, Any], settings: list[dict[str, str]]) -> None:
    """Raise ConvertError unless the remote has a code for each of the settings."""
    encoder = irlingo_net.integration_module("encoder")
    loaded = encoder.Remote(remote, "converted")
    for requested in settings:
        try:
            loaded.encode(dict(requested))
        except encoder.EncodeError as err:
            raise ConvertError(f"no code for {requested}: {err}") from err


def without_noise(durations: list[int]) -> list[int]:
    """The code without what a Broadlink picked up before it: a mark followed
    by a space longer than any header, e.g. 263 µs and then 58 ms."""
    while len(durations) > 2 and durations[1] >= NOISE_GAP:
        durations = durations[2:]
    return durations


def _temperature(number: float) -> str:
    return str(int(number)) if number == int(number) else str(number)


def _where(features: dict[str, str]) -> str:
    return ", ".join(f"{name} {value}" for name, value in features.items() if name != "power")


# --------------------------------------------------------------- keys


def key_captures(platform: str, data: dict[str, Any]) -> list[dict[str, Any]]:
    """The captures of a TV's, fan's or light's file: a key per command."""
    commands = data.get("commands")
    if not isinstance(commands, dict):
        raise ConvertError("no commands")
    captures: dict[str, Any] = {}

    def add(name: str, code: Any) -> None:
        if code in (None, "", []) or isinstance(code, dict):
            return
        key = name
        n = 2
        while key in captures:
            key = f"{name}_{n}"
            n += 1
        captures[key] = code

    for command, code in commands.items():
        if platform == "media_player":
            if command in ("sources", "sound_modes") and isinstance(code, dict):
                for source, source_code in code.items():
                    add(key_name(source), source_code)
            elif command.isdigit() and len(command) == 1:
                add(f"KEY_{command}", code)
            else:
                add(MEDIA_KEYS.get(command, key_name(command)), code)
        elif platform == "fan":
            if command in ("default", "forward", "reverse") and isinstance(code, dict):
                prefix = "" if command == "default" else f"{command.upper()}_"
                for speed, speed_code in code.items():
                    add(prefix + key_name(speed), speed_code)
            else:
                add(key_name(command), code)
        else:
            add(LIGHT_KEYS.get(command, key_name(command)), code)
    if not captures:
        raise ConvertError("no commands with codes")
    return [{"features": {"key": key}, "code": code, "where": key} for key, code in captures.items()]


def device_types(platform: str, data: dict[str, Any]) -> list[str]:
    if platform == "climate":
        return ["climate"]
    if platform in ("fan", "light"):
        return [platform]
    text = " ".join([str(data.get("manufacturer", ""))] + [str(m) for m in data.get("supportedModels", [])]).lower()
    if re.search(r"sound ?bar|speaker|amplifier|receiver|\bavr\b|audio|hi-?fi|stereo", text):
        return ["audio"]
    if re.search(r"projector", text):
        return ["projector"]
    return ["tv"]


# --------------------------------------------------------------- converting


def convert(path: Path) -> dict[str, Any]:
    """The remote of a SmartIR file and where it goes, or the reason it
    cannot be converted: {"source", "platform", "result", ...}."""
    platform = path.parent.name
    source = f"{platform}/{path.name}"
    report: dict[str, Any] = {"source": source, "platform": platform}
    try:
        if platform not in PLATFORMS:
            raise ConvertError(f"not in a SmartIR platform's directory ({', '.join(PLATFORMS)})")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as err:
            raise ConvertError(f"cannot be read: {err}") from None
        if not isinstance(data, dict):
            raise ConvertError("not a SmartIR code file")
        controller = str(data.get("supportedController", ""))
        encoding = str(data.get("commandsEncoding", ""))
        report.update(manufacturer=str(data.get("manufacturer", "")).strip(), models=data.get("supportedModels", []))
        if controller in ("Xiaomi", "MQTT") and encoding != "Pronto":
            raise ConvertError(f"codes of {controller} ({encoding}) cannot be decoded")
        captures = climate_captures(data) if platform == "climate" else key_captures(platform, data)
        frequencies = set()
        for capture in captures:
            durations, frequency = decode(capture.pop("code"), controller, encoding)
            capture["durations"] = without_noise(durations)
            if len(capture["durations"]) > MAX_DURATIONS:
                raise ConvertError(
                    f"{capture['where'] or 'a code'}: {len(capture['durations'])} marks and spaces, "
                    f"more than irlingo sends ({MAX_DURATIONS})"
                )
            if frequency:
                frequencies.add(frequency)
        if controller == "Broadlink" and encoding != "Pronto":
            for capture, durations in zip(captures, snapped([c["durations"] for c in captures]), strict=True):
                capture["durations"] = durations
        if frequencies:
            frequency = round(sum(frequencies) / len(frequencies))
        else:
            frequency = carrier_of(folder_of(report["manufacturer"]), platform == "climate")
        glitches = 0
        if platform == "climate":
            on = next((c for c in captures if c["features"].get("power") == POWER_ON), None)
            settings = [c for c in captures if c["features"].get("power") not in ("OFF", POWER_ON)]
            if on is not None and (closest := _closest(on, settings)) is not None and not _differences(on, closest):
                # The code of a setting: it switches the unit on as it is
                captures = [c for c in captures if c is not on]
                report["on_bits"] = 0
            captures, glitches = order_climate(captures)
        for capture in captures:
            capture["frequency"] = frequency
        remote = derive(platform, captures, describe(data, source), device_types(platform, data), frequency)
        whole = whole_captures(remote, captures) if platform == "climate" else []
        odd = [c for c in whole if c["features"].get("power") not in ("OFF", POWER_ON)]
        if odd and len(odd) <= ODD_SHARE * len(captures):
            left_out = {id(c) for c in odd}
            captures = [c for c in captures if id(c) not in left_out]
            remote = derive(platform, captures, describe(data, source), device_types(platform, data), frequency)
            builds(remote, [c["features"] for c in odd])
            glitches += len(odd)
            whole = whole_captures(remote, captures)
        # Codes no template explains are kept whole, as overrides or variants:
        # the report counts them
        if any(c["features"].get("power") == POWER_ON for c in captures):
            on = next(c for c in captures if c["features"].get("power") == POWER_ON)
            on_bits = power_on_override(remote, on, captures)
            report["on_bits"] = on_bits
            captures = [c for c in captures if c["features"].get("power") != POWER_ON]
        # The file it came from, and how many of its codes are kept whole
        # (the tests that check every remote leave out those of many)
        origin = {"smartir": source, **({"whole": len(whole)} if whole else {})}
        remote = {"description": remote.pop("description"), "source": origin, **remote}
        report.update(result="converted", remote=remote, codes=len(captures), glitches=glitches, whole=len(whole))
    except ConvertError as err:
        report.update(result="not converted", reason=str(err))
    except Exception as err:  # noqa: BLE001 - one file's fault must not end a run of hundreds
        report.update(result="not converted", reason=f"failed: {type(err).__name__}: {err}")
    return report


def derive(
    platform: str, captures: list[dict[str, Any]], description: str, types: list[str], frequency: int
) -> dict[str, Any]:
    """The remote ir2irlingo derives from the captures, checked to send every
    one of them. A TV's, fan's or light's codes sent several times (Sony) are
    derived from their first frame, as recording does."""
    if platform != "climate":
        record = irlingo_net.integration_module("record")
        codes = [(c["features"]["key"], c["durations"]) for c in captures]
        try:
            text = record.derive_remote(codes, description, types, frequency, dutycycle=DUTYCYCLE)
        except record.RecordError as err:
            raise ConvertError(str(err)) from None
        return json.loads(text)
    remote = None
    error = ""
    for fallback in (False, True):
        try:
            remote, failures = ir2irlingo.build_remote(captures, description, DUTYCYCLE, fallback=fallback)
        except ir2irlingo.Ir2IrlingoError as err:
            remote, error = None, str(err).split("\n")[0]
            continue
        if not failures:
            break
        remote, error = None, f"the remote does not send the codes of {failures[0][0]['where']}"
    if remote is None:
        raise ConvertError(error)
    missed = ir2irlingo.check_remote(remote, captures)
    if missed and len(missed) <= max(1, len(captures) // 100) and len(captures) >= 50:
        # One recording in a hundred unlike the protocol of all the others: a
        # glitch too; derived again without it
        kept = [c for c in captures if c not in missed]
        if not any(c["features"].get("power") in ("OFF", POWER_ON) for c in missed):
            return derive(platform, kept, description, types, frequency)
    if missed:
        raise ConvertError(
            f"the remote does not send {len(missed)} of {len(captures)} codes, e.g. {missed[0]['where']}"
        )
    ordered: dict[str, Any] = {"description": remote.pop("description"), "types": types}
    if fahrenheit(captures):
        ordered["temperatureunit"] = "F"
    ordered.update(remote)
    return ordered


# --------------------------------------------------------------- duplicates

# A converted remote is a duplicate of a remote that sends this share of its
# codes bit for bit (an air conditioner's settings, a remote's keys)
SAME_CODES = 0.5


def code_prints(remote: dict[str, Any]) -> set[str]:
    """Fingerprints of a remote's codes, of every duration's rank (so the same
    bits, whatever the timings): each key, or for an air conditioner each
    combination of mode, temperature and fan, powered on, other settings as
    its template has them."""
    identify = irlingo_net.integration_module("identify")
    encoder = irlingo_net.integration_module("encoder")
    loaded = encoder.Remote(remote, "remote")
    features = loaded.features
    if "key" in features:
        settings = [{"key": key} for key in features["key"]]
    else:
        settings = [{"power": "ON"} if "ON" in features.get("power", {}) else {}]
        for name in ("mode", "temperature", "fan"):
            if name in features:
                settings = [{**st, name: value} for st in settings for value in features[name]]
    prints = set()
    for requested in settings:
        try:
            timings = loaded.timings(loaded.encode(requested))
        except encoder.EncodeError:
            continue
        frame = identify.first_frame(timings, identify.FRAME_GAPS[1], None)
        if (value := identify.fingerprint(frame)) is not None:
            prints.add(value)
    return prints


@functools.cache
def known_prints(directory: Path) -> dict[str, frozenset[str]]:
    """The code fingerprints of the remotes in a directory, by manufacturer/remote."""
    known = {}
    for path in sorted(directory.glob("*/*.json")):
        if path.name == "index.json":
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        # Remotes converted from SmartIR before are no duplicates of their own files
        smartir = isinstance(data, dict) and isinstance(data.get("source"), dict) and "smartir" in data["source"]
        if isinstance(data, dict) and isinstance(data.get("features"), dict) and not smartir:
            data.pop("tests", None)
            try:
                known[f"{path.parent.name}/{path.stem}"] = frozenset(code_prints(data))
            except Exception:  # noqa: BLE001 - a remote the encoder cannot read is no duplicate
                continue
    return known


def duplicate_of(prints: set[str], others: dict[str, frozenset[str]]) -> str | None:
    """The remote among others that sends most of these codes, at least
    SAME_CODES of them, or None."""
    if not prints:
        return None
    best, share = None, 0.0
    for name, theirs in others.items():
        found = len(prints & theirs) / len(prints)
        if found > share:
            best, share = name, found
    return best if share >= SAME_CODES else None


def remove_duplicates(reports: list[dict[str, Any]], known: Path | None) -> None:
    """Mark converted remotes that duplicate one of irlingo's (in known) or
    an earlier converted one, which gets their models: the remotes with most
    codes are kept first."""
    others: dict[str, frozenset[str]] = dict(known_prints(known)) if known else {}
    kept: dict[str, dict[str, Any]] = {}
    order = sorted((r for r in reports if r.get("remote") is not None), key=lambda r: (-r["codes"], r["source"]))
    for report in order:
        prints = code_prints(report["remote"])
        twin = duplicate_of(prints, others)
        if twin is None:
            name = f"smartir:{report['source']}"
            others[name] = frozenset(prints)
            kept[name] = report
            continue
        report.update(result="duplicate", duplicate_of=twin)
        report.pop("remote")
        if twin in kept:
            models = kept[twin].setdefault("also", [])
            models += [str(m) for m in report.get("models") or []]
            remote = kept[twin]["remote"]
            text, credit = remote["description"].rsplit(". Converted from", 1)
            also = ", ".join(dict.fromkeys(m.strip() for m in models if m.strip()))
            remote["description"] = f"{text.split('; also ')[0]}; also {also}. Converted from{credit}"


def files(paths: list[Path]) -> list[Path]:
    found = []
    for path in paths:
        if path.is_dir():
            found += sorted(path.glob("*.json")) or sorted(path.glob("*/*.json"))
        else:
            found.append(path)
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("paths", nargs="+", type=Path, help="SmartIR code files or directories of them")
    parser.add_argument("-o", "--output", type=Path, default=Path("."), help="where to write the remotes")
    parser.add_argument("--report", type=Path, help="write a JSON Lines report of every file")
    parser.add_argument("-j", "--jobs", type=int, default=1, help="files converted at once")
    parser.add_argument(
        "--known",
        type=Path,
        help="irlingo's remotes (conf/remotes): a converted remote sending the same codes as one of them, "
        "or as another converted remote, is left out as a duplicate",
    )
    parser.add_argument("--markdown", type=Path, help="write a page of each file's irlingo remote, or why it has none")
    args = parser.parse_args(argv)
    paths = files(args.paths)
    with ProcessPoolExecutor(args.jobs) if args.jobs > 1 else _Serial() as pool:
        reports = []
        for report in pool.map(convert, paths):
            reports.append(report)
            if len(paths) > PROGRESS and len(reports) % PROGRESS == 0:
                print(f"{len(reports)} of {len(paths)} files", file=sys.stderr, flush=True)
    if args.known is not None:
        remove_duplicates(reports, args.known)
    converted = 0
    lines = []
    for report in reports:
        remote = report.pop("remote", None)
        if remote is not None:
            target = args.output / folder_of(report["manufacturer"]) / f"{name_of(report)}.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(ir2irlingo.to_json(remote) + "\n")
            report["remote"] = target.relative_to(args.output).with_suffix("").as_posix()
            converted += 1
        elif report["result"] == "duplicate":
            print(f"{report['source']}: the same codes as {report['duplicate_of']}", file=sys.stderr)
        else:
            print(f"{report['source']}: {report['reason']}", file=sys.stderr)
        lines.append(json.dumps(report, ensure_ascii=False))
    if args.report:
        args.report.write_text("\n".join(lines) + "\n")
    if args.markdown:
        args.markdown.write_text(markdown(reports))
    print(f"{converted} of {len(reports)} files converted", file=sys.stderr)
    return 0 if converted or not reports else 1


# SmartIR's manufacturer names (as slugs) that are irlingo's folders of other
# names, or misspelt
FOLDERS = {
    "dalkin": "daikin",
    "general_electric": "ge",
    "ggeneral_electric": "ge",
    "mitsubishi_electric": "mitsubishi",
    "mitsubishi_electric_starmex": "mitsubishi",
    "mitsubishi_heavy_industries": "mitsubishi_heavy",
    "olimpia_splendid": "olimpia",
}


def folder_of(manufacturer: Any) -> str:
    """The folder of a manufacturer's remotes: its name without what is in
    parentheses (e.g. a model), as irlingo names it."""
    name = slug(re.sub(r"\(.*?\)", "", str(manufacturer or "")))
    return FOLDERS.get(name, name)


PLATFORM_NAMES = {
    "climate": "Air conditioners",
    "media_player": "TVs and media players",
    "fan": "Fans",
    "light": "Lights",
}


def markdown(reports: list[dict[str, Any]]) -> str:
    """A page listing, for each SmartIR code file, the irlingo remote that
    sends its codes, or why there is none."""
    by_source = {r["source"]: r for r in reports}

    def remote_of(report: dict[str, Any]) -> str | None:
        while report.get("result") == "duplicate":
            twin = report["duplicate_of"]
            if not twin.startswith("smartir:"):
                return twin
            report = by_source.get(twin[len("smartir:") :], {})
        return report.get("remote", "").removesuffix(".json") or None

    lines = [
        "# SmartIR's code files in irlingo",
        "",
        "Which irlingo remote sends the codes of each of [SmartIR](https://github.com/smartHomeHub/SmartIR)'s"
        " code files (MIT license), made by `tools/smartir2irlingo.py`; see"
        " [irlingo compared with SmartIR](smartir.md). Several files with the same codes share a remote;"
        " a file whose codes irlingo already had uses that remote.",
    ]

    def number(report: dict[str, Any]) -> tuple[int, str]:
        stem = Path(report["source"]).stem
        return (int(stem), "") if stem.isdigit() else (0, stem)

    for platform, title in PLATFORM_NAMES.items():
        rows = sorted((r for r in reports if r.get("platform") == platform), key=number)
        if not rows:
            continue
        lines += ["", f"## {title}", "", "| SmartIR | Manufacturer | Models | irlingo remote |", "|---|---|---|---|"]
        for r in rows:
            models = ", ".join(str(m).strip() for m in r.get("models") or [] if str(m).strip())
            remote = remote_of(r)
            cell = f"`{remote}`" if remote else f"none: {r.get('reason', '')}"
            cells = [Path(r["source"]).stem, str(r.get("manufacturer") or ""), models, cell]
            # | ends a cell; * would be bold or italics
            lines.append("| " + " | ".join(c.replace("|", "/").replace("*", "\\*") for c in cells) + " |")
    return "\n".join(lines) + "\n"


def name_of(report: dict[str, Any]) -> str:
    """The remote's file name: its first model, with hvac_ for an air conditioner, and the SmartIR number."""
    models = [str(m) for m in report.get("models") or [] if str(m).strip()]
    number = Path(report["source"]).stem
    name = slug(models[0])[:40] if models else "remote"
    return f"{'hvac_' if report['platform'] == 'climate' else ''}{name}_smartir{number}"


class _Serial:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def map(self, function, items):
        return map(function, items)


if __name__ == "__main__":
    sys.exit(main())
