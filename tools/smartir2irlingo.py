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
  has an off code), mode, temperature, fan and swing, each code built from the
  protocol ir2irlingo finds, so the climate entity sends any setting;
- other devices become a remote with a key per command, e.g. KEY_VOLUMEUP, a
  TV's sources (HDMI1) and a fan's speeds (LOW, FORWARD_HIGH).

A remote is written only when it sends every code of the file as SmartIR
recorded it (within ir2irlingo's tolerance); otherwise the file is reported
with the reason. Files of Xiaomi's controller (a compressed format of its
own) and of MQTT, and air conditioners whose files have an on code, sent
before a setting when they are off, are reported as not convertible. An air
conditioner in Fahrenheit gets "temperatureunit": "F".

Usage: smartir2irlingo.py [-o DIR] [--report FILE] PATH...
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
# An air conditioner's codes kept whole, one per combination of settings,
# that a remote may have: e.g. a special mode whose code is a frame of its own
MAX_WHOLE = 2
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
    return f"{what}. Converted from SmartIR's {source} (MIT license, github.com/smartHomeHub/SmartIR)"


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
    if commands.get("on") not in (None, "", [], [""]):
        raise ConvertError("an on code sent before every setting, which irlingo's climate entity does not send")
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
    off = [c for c in captures if c["features"].get("power") == "OFF"]
    states = [c for c in captures if c["features"].get("power") != "OFF"]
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

    lengths: dict[int, list[dict[str, Any]]] = {}
    for c in clean:
        lengths.setdefault(len(c["durations"]), []).append(c)
    groups = sorted(lengths.values(), key=len, reverse=True)
    ordered = [c for group in groups for c in ordered_group(group)]
    base = state(ordered[0])
    for c in off:
        c["features"] = {"power": "OFF", **dict(zip(settings, base, strict=True))}
    return ordered + off, len(glitch)


def whole_captures(remote: dict[str, Any], captures: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The codes the remote keeps whole rather than building them from its
    features: the codes of variants (templates of their own) that build only
    one or two of the codes, as ir2irlingo writes codes it cannot explain."""
    encoder = irlingo_net.integration_module("encoder")
    loaded = encoder.Remote(remote, "converted")
    by_variant: dict[int, list[dict[str, Any]]] = {}
    for capture in captures:
        definition = loaded._select_definition(dict(capture["features"]))  # noqa: SLF001
        if definition is not remote:
            by_variant.setdefault(id(definition), []).append(capture)
    return [c for group in by_variant.values() if len(group) <= 2 for c in group]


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
            if frequency:
                frequencies.add(frequency)
        if controller == "Broadlink" and encoding != "Pronto":
            for capture, durations in zip(captures, snapped([c["durations"] for c in captures]), strict=True):
                capture["durations"] = durations
        if frequencies:
            frequency = round(sum(frequencies) / len(frequencies))
        else:
            frequency = carrier_of(slug(report["manufacturer"]), platform == "climate")
        glitches = 0
        if platform == "climate":
            captures, glitches = order_climate(captures)
        for capture in captures:
            capture["frequency"] = frequency
        remote = derive(platform, captures, describe(data, source), device_types(platform, data), frequency)
        whole = whole_captures(remote, captures) if platform == "climate" else []
        odd = [c for c in whole if c["features"].get("power") != "OFF"]
        if odd and len(odd) <= ODD_SHARE * len(captures):
            left_out = {id(c) for c in odd}
            captures = [c for c in captures if id(c) not in left_out]
            remote = derive(platform, captures, describe(data, source), device_types(platform, data), frequency)
            builds(remote, [c["features"] for c in odd])
            glitches += len(odd)
            whole = whole_captures(remote, captures)
        if len(whole) > MAX_WHOLE:
            raise ConvertError(f"{len(whole)} codes kept whole, not built from the remote's features")
        report.update(result="converted", remote=remote, codes=len(captures), glitches=glitches, whole=len(whole))
    except ConvertError as err:
        report.update(result="not converted", reason=str(err))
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
        if not any(c["features"].get("power") == "OFF" for c in missed):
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
        if isinstance(data, dict) and isinstance(data.get("features"), dict):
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
    args = parser.parse_args(argv)
    paths = files(args.paths)
    with ProcessPoolExecutor(args.jobs) if args.jobs > 1 else _Serial() as pool:
        reports = list(pool.map(convert, paths))
    if args.known is not None:
        remove_duplicates(reports, args.known)
    converted = 0
    lines = []
    for report in reports:
        remote = report.pop("remote", None)
        if remote is not None:
            target = args.output / slug(report["manufacturer"]) / f"{name_of(report)}.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(ir2irlingo.to_json(remote) + "\n")
            report["remote"] = str(target.relative_to(args.output))
            converted += 1
        elif report["result"] == "duplicate":
            print(f"{report['source']}: the same codes as {report['duplicate_of']}", file=sys.stderr)
        else:
            print(f"{report['source']}: {report['reason']}", file=sys.stderr)
        lines.append(json.dumps(report, ensure_ascii=False))
    if args.report:
        args.report.write_text("\n".join(lines) + "\n")
    print(f"{converted} of {len(reports)} files converted", file=sys.stderr)
    return 0 if converted or not reports else 1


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
