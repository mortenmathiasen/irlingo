"""Improving one of irlingo's remotes with keys recorded from the real remote:
keys it lacks are added, keys whose code differs are corrected, keys it sends
right are confirmed, and a measured carrier replaces the remote's.

Used by the options flow, which keeps the improved remote among the user's
own (config/irlingo/remotes, where it takes the place of irlingo's), and by
tools/shared_remote.py, which proposes a shared improvement for the next
release. Nothing is ever removed from a remote: other devices may use the
keys this one does not have.

An added or corrected key's code is written with the remote's own symbols,
each recorded mark and space taken as the symbol within TOLERANCE of it;
durations no symbol has get new symbols. A remote whose template sends
nothing of its own (separators only, as converted LIRC remotes have) gets the
code as the key's value; others get a variant for the key.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass, field
from itertools import combinations
import re
from typing import Any

from .const import MODE_GUESSES
from .encoder import EncodeError, Remote
from .identify import first_frame
from .record import (
    CODE_GAP,
    DUTYCYCLE,
    FREQUENCY,
    SETTINGS,
    Recording,
    SettingsRecording,
    _ir2irlingo,
    describe,
    received_settings,
    same_code,
)

# A recorded mark or space is a symbol's when within this of its duration
TOLERANCE = 0.25
# Names for new symbols, as tools/ir2irlingo.py names them
SYMBOL_NAMES = "HWABCDEFGIJKLMNOPQRSTUVXYZabcdefghijklmnopqrstuvwxyz23456789"
# A measured carrier replaces the remote's when it differs by this much
FREQUENCY_CHANGE = 1000
DUTYCYCLE_CHANGE = 0.1

# The first line of a capture file improving a remote, and its carrier
IMPROVES = re.compile(r"^improves ([^\s,;]+/[^\s,;]+)")
CARRIER = re.compile(r"; carrier: (\d+) Hz, (\d+) %")


class ImproveError(Exception):
    """The recording cannot improve the remote."""


@dataclass
class Improvement:
    """The improved remote file, and what changed."""

    data: dict[str, Any]
    confirmed: list[str] = field(default_factory=list)
    added: list[str] = field(default_factory=list)
    corrected: list[str] = field(default_factory=list)
    # keys recorded under another name than the remote's key sending the code
    same_as: dict[str, str] = field(default_factory=dict)
    # the new carrier frequency and duty cycle, when it changed
    carrier: tuple[int, float] | None = None
    # an air conditioner's settings it cannot be made to send
    unmatched: list[str] = field(default_factory=list)
    # what was recorded: keys, or an air conditioner's settings
    settings: bool = False

    @property
    def changed(self) -> bool:
        """Whether the remote changed."""
        return bool(self.added or self.corrected or self.carrier)


def improvement_header(name: str, carrier: tuple[int, float] | None) -> str:
    """The first line of a capture file improving a remote."""
    header = f"improves {name}, recorded in Home Assistant, with irlingo's Home Assistant integration"
    if carrier is not None:
        header += f"; carrier: {carrier[0]} Hz, {round(carrier[1] * 100)} %"
    return header


def improved_remote(header: str) -> str | None:
    """The remote a capture file's first line says it improves, if any."""
    match = IMPROVES.match(header.lstrip("# "))
    return match.group(1) if match else None


def key_code(remote: Remote, key: str, toggled: bool = False) -> list[int] | None:
    """The durations of a key's code as a receiver gets them, or None."""
    try:
        return first_frame(remote.timings(remote.encode({"key": key}, toggled)), CODE_GAP)
    except EncodeError:
        return None


def sends(remote: Remote, key: str, durations: Sequence[int]) -> bool:
    """Whether the remote sends this code for the key (either toggle state)."""
    for toggled in (False, True) if remote.has_toggle else (False,):
        code = key_code(remote, key, toggled)
        if code is not None and same_code(code, durations):
            return True
    return False


def matching_key(remote: Remote, durations: Sequence[int]) -> str | None:
    """The remote's key sending this code, if any."""
    keys = remote.features.get("key", {})
    return next((key for key in keys if sends(remote, key, durations)), None)


def _off(value: int, wanted: int) -> float:
    return abs(value - wanted) / max(value, wanted, 1)


def to_symbols(durations: Sequence[int], definitions: dict[str, Any]) -> str:
    """A code in symbols, adding symbols for durations none has."""
    code = []
    for i in range(0, len(durations), 2):
        mark = int(durations[i])
        space = int(durations[i + 1]) if i + 1 < len(durations) else None
        best: tuple[float, str] | None = None
        for symbol, spec in definitions.items():
            if not isinstance(spec, dict) or not spec.get("mark"):
                continue
            off = _off(mark, int(spec["mark"]))
            if space is not None:
                off = max(off, _off(space, int(spec.get("space", 0))))
            if off <= TOLERANCE and (best is None or off < best[0]):
                best = (off, symbol)
        if best is None:
            symbol = next((s for s in SYMBOL_NAMES if s not in definitions), None)
            if symbol is None:
                raise ImproveError("the remote has no names left for new symbols")
            definitions[symbol] = {"mark": mark, "space": space or 0}
            best = (0.0, symbol)
        code.append(best[1])
    return "".join(code)


def _place(data: dict[str, Any], key: str, code: str, toggled: str | None) -> None:
    """Make the remote send this code for the key."""
    keys = data["features"]["key"]
    variants = [v for v in data.get("variants", []) if not (isinstance(v, dict) and v.get("when") == {"key": key})]
    template = data.get("template", "")
    plain = isinstance(template, str) and set(template) <= {"-"} and not data.get("checksums")
    if plain and not data.get("overrides"):
        keys[key] = code
        if len(code) > len(template):
            data["template"] = "-" * len(code)
        if toggled is not None:
            toggles = data.setdefault("toggle", {}).setdefault("key", {})
            toggles[key] = toggled
            if len(toggled) > len(data["template"]):
                data["template"] = "-" * len(toggled)
    else:
        keys[key] = ""
        variants.insert(0, {"when": {"key": key}, "template": code})
    if variants:
        data["variants"] = variants
    else:
        data.pop("variants", None)


def improve(data: Mapping[str, Any], name: str, recording: Recording) -> Improvement:
    """The remote improved with the recorded keys; raises ImproveError when
    it has no keys, or the improved remote does not send a recorded code."""
    features = data.get("features")
    if not isinstance(features, dict) or not isinstance(features.get("key"), dict):
        raise ImproveError(f"{name} has no keys")
    without_tests = {k: v for k, v in data.items() if k != "tests"}
    try:
        remote = Remote(deepcopy(without_tests), name)
    except EncodeError as err:
        raise ImproveError(str(err)) from err
    result = Improvement(deepcopy(dict(data)))
    new = result.data
    definitions = new.setdefault("symboldefinitions", {})
    for key, durations in recording.codes:
        if key in features["key"] and sends(remote, key, durations):
            result.confirmed.append(key)
            continue
        other = matching_key(remote, durations)
        if other is not None and other != key:
            result.same_as[key] = other
            continue
        toggled = recording.toggles.get(key)
        code = to_symbols(durations, definitions)
        toggled_code = to_symbols(toggled, definitions) if toggled is not None else None
        (result.corrected if key in features["key"] else result.added).append(key)
        _place(new, key, code, toggled_code)
    result.carrier = _carrier(data, remote, recording.header)
    if result.carrier is not None:
        new["frequency"], new["dutycycle"] = result.carrier
    # The improved remote must send every key as recorded
    try:
        check = Remote({k: v for k, v in deepcopy(new).items() if k != "tests"}, name)
    except EncodeError as err:
        raise ImproveError(str(err)) from err
    for key in result.added + result.corrected:
        durations = dict(recording.codes)[key]
        if not sends(check, key, durations):
            raise ImproveError(f"the improved remote does not send the code of {key}")
    return result


def _carrier(data: Mapping[str, Any], remote: Remote, header: str) -> tuple[int, float] | None:
    """The carrier in the header, when it differs enough from the remote's."""
    match = CARRIER.search(header)
    if not match:
        return None
    frequency, dutycycle = int(match.group(1)), int(match.group(2)) / 100
    old_frequency = remote.frequency or FREQUENCY
    old_dutycycle = data.get("dutycycle", DUTYCYCLE)
    old_dutycycle = old_dutycycle if isinstance(old_dutycycle, (int, float)) else DUTYCYCLE
    if abs(frequency - old_frequency) >= FREQUENCY_CHANGE or abs(dutycycle - old_dutycycle) >= DUTYCYCLE_CHANGE:
        return frequency, round(dutycycle, 2)
    return None


# ------------------------------------------------------------ air conditioners


def settings_code(remote: Remote, state: Mapping[str, str]) -> list[int] | None:
    """The durations of an air conditioner's code for these settings as a
    receiver gets them, or None when the remote cannot send them."""
    try:
        return received_settings(remote.timings(remote.encode(state)))
    except EncodeError:
        return None


def sends_settings(remote: Remote, state: Mapping[str, str], durations: Sequence[int]) -> bool:
    """Whether the remote sends this code for these settings."""
    features = remote.features
    if any(value not in features.get(name, {}) for name, value in state.items()):
        return False
    code = settings_code(remote, state)
    return code is not None and same_code(code, durations)


# Values of each setting tried when decoding a code: those whose bits match best
DECODE_CANDIDATES = 3


def decode_settings(remote: Remote, durations: Sequence[int]) -> dict[str, str] | None:
    """The settings (power, mode, temperature, fan) for which the remote
    sends this code, if any: for each setting the values whose bits match
    the code best, their combinations then encoded to compare."""
    features = remote.features
    names = [n for n in SETTINGS if n in features]
    data = remote.data
    if "mode" not in names or not isinstance(data.get("template"), str):
        return None
    definitions = deepcopy(data.get("symboldefinitions") or {})
    positions = _bits(data, definitions)
    try:
        symbols = to_symbols(durations, definitions)
    except ImproveError:
        return None
    if len(symbols) != len(positions):
        return None
    code = dict(zip(positions, symbols, strict=True))
    choices: list[dict[str, str]] = [{}]
    for name in names:
        scored = []
        for value, overlay in features[name].items():
            overlay = overlay if isinstance(overlay, str) else ""
            wrong = sum(1 for i, c in enumerate(overlay) if c != " " and i in code and code[i] != c)
            scored.append((wrong, value))
        best = [value for _, value in sorted(scored, key=lambda item: item[0])[:DECODE_CANDIDATES]]
        choices = [c | {name: v} for c in choices for v in best]
    for state in choices:
        sent = settings_code(remote, state)
        if sent is not None and same_code(sent, durations):
            return state
    return None


def _mode(state: Mapping[str, str]) -> str:
    if state.get("power") == "OFF" or state.get("mode") == "OFF":
        return "off"
    return MODE_GUESSES.get(state.get("mode", "").upper(), state.get("mode", ""))


def _same_settings(recorded: Mapping[str, str], decoded: Mapping[str, str], fans: dict[str, str]) -> bool:
    """Whether a remote's settings are the recorded ones in its own names;
    fans maps recorded fan speeds to the remote's, one to one."""
    if _mode(recorded) != _mode(decoded):
        return False
    if _mode(recorded) == "off":
        return True
    try:
        if "temperature" in recorded and float(recorded["temperature"]) != float(decoded.get("temperature", "nan")):
            return False
    except ValueError:
        return False
    if "fan" in recorded and "fan" in decoded:
        wanted = fans.setdefault(recorded["fan"], decoded["fan"])
        if wanted != decoded["fan"] or list(fans.values()).count(decoded["fan"]) > 1:
            return False
    return True


def alternatives(remotes: Iterable[tuple[str, Mapping[str, Any]]], recording: SettingsRecording) -> list[str]:
    """irlingo's air conditioner remotes sending every recorded state, with
    the same mode and temperature in their own names: e.g. another variant
    of the manufacturer's remote, with other names for its fan speeds."""
    lengths = {len(code) for _, code in recording.states}
    found = []
    for name, data in remotes:
        try:
            remote = Remote({k: v for k, v in data.items() if k != "tests"}, name)
        except EncodeError:
            continue
        if "mode" not in remote.features:
            continue
        probe = {n: next(iter(remote.features[n])) for n in SETTINGS if n in remote.features}
        if probe.get("power") == "OFF":
            probe["power"] = "ON"
        code = settings_code(remote, probe)
        if code is None or not any(abs(len(code) - length) <= 2 for length in lengths):
            continue
        fans: dict[str, str] = {}
        for state, durations in recording.states:
            decoded = decode_settings(remote, durations)
            if decoded is None or not _same_settings(state, decoded, fans):
                break
        else:
            found.append(name)
    return found


def _bits(definition: Mapping[str, Any], definitions: Mapping[str, Any]) -> list[int]:
    """The positions of a template sending something: not separators."""
    template = definition.get("template", "")
    return [
        i
        for i, symbol in enumerate(template)
        if not (isinstance(definitions.get(symbol), dict) and not definitions[symbol].get("mark"))
    ]


def improve_settings(data: Mapping[str, Any], name: str, recording: SettingsRecording) -> Improvement:
    """An air conditioner's remote improved with recorded settings: values it
    lacks are added to their feature, codes it sends otherwise are corrected
    by overrides of the fewest settings that hold for every recording, and
    its checksums are computed again. Raises ImproveError when it is no
    air conditioner's remote, or the change makes it send a confirmed state
    otherwise."""
    features = data.get("features")
    if not isinstance(features, dict) or "key" in features or "mode" not in features:
        raise ImproveError(f"{name} is not an air conditioner's remote")
    ir2irlingo = _ir2irlingo()
    try:
        remote = Remote({k: v for k, v in deepcopy(dict(data)).items() if k != "tests"}, name)
    except EncodeError as err:
        raise ImproveError(str(err)) from err
    result = Improvement(deepcopy(dict(data)), settings=True)
    new = result.data
    definitions = new.setdefault("symboldefinitions", {})
    recorded: dict[str, str] = {}
    for state, durations in recording.states:
        label = describe(state)
        if sends_settings(remote, state, durations):
            result.confirmed.append(label)
            continue
        if any(setting not in features for setting in state):
            result.unmatched.append(f"{label} (the remote has no such setting)")
            continue
        definition = ir2irlingo.select_definition(new, state)
        positions = _bits(definition, definitions)
        symbols = to_symbols(durations, definitions)
        if len(symbols) != len(positions):
            result.unmatched.append(f"{label} (a code of another length)")
            continue
        code = [" "] * len(definition["template"])
        for position, symbol in zip(positions, symbols, strict=True):
            code[position] = symbol
        recorded[label] = "".join(code)
        # A variant has its own features, or none
        values = new["features"] if definition is new else definition.get("features", {})
        added = False
        for setting, value in state.items():
            if value in values.get(setting, {}):
                continue
            if setting not in values:
                break
            owned = {i for overlay in values[setting].values() for i, c in enumerate(overlay) if c != " "}
            values[setting][value] = "".join(code[i] if i in owned else " " for i in range(len(code))).rstrip()
            result.added.append(f"{setting} {value}")
            added = True
        sent = ir2irlingo.encode_remote(_plain(new), state)
        written = {p for spec in definition.get("checksums", []) for p in ir2irlingo.unit_positions(sent, spec)}
        differing = [p for p in positions if sent[p] != code[p] and p not in written]
        if differing:
            condition = _condition(state, recording, recorded, differing)
            override = "".join(code[i] if i in differing else " " for i in range(len(code))).rstrip()
            definition.setdefault("overrides", []).append({"when": condition, "code": override})
        if differing or not added:
            result.corrected.append(label)
    result.carrier = _carrier(data, remote, recording.header)
    if result.carrier is not None:
        new["frequency"], new["dutycycle"] = result.carrier
    # The improved remote sends every state as recorded, or the change is refused
    try:
        check = Remote({k: v for k, v in deepcopy(new).items() if k != "tests"}, name)
    except EncodeError as err:
        raise ImproveError(str(err)) from err
    for state, durations in recording.states:
        label = describe(state)
        if label in result.unmatched or any(label in u for u in result.unmatched):
            continue
        if not sends_settings(check, state, durations):
            if label in result.confirmed:
                raise ImproveError(f"the improvement would change the code of {label}")
            result.corrected = [c for c in result.corrected if c != label]
            result.unmatched.append(f"{label} (its checksum or structure differs)")
    if result.unmatched and not result.added and not result.corrected and not result.carrier:
        result.data = deepcopy(dict(data))
    return result


def _plain(data: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in data.items() if k != "tests"}


def _condition(
    state: Mapping[str, str], recording: SettingsRecording, recorded: Mapping[str, str], differing: list[int]
) -> dict[str, str]:
    """The fewest of these settings under which every state recorded has the
    differing positions as this one: the settings the code depends on."""
    code = recorded[describe(state)]
    names = [n for n in SETTINGS if n in state] + [n for n in state if n not in SETTINGS]
    for size in range(1, len(names) + 1):
        for chosen in combinations(names, size):
            condition = {n: state[n] for n in chosen}
            holding = [
                recorded.get(describe(other))
                for other, _ in recording.states
                if all(other.get(n) == v for n, v in condition.items())
            ]
            if all(c is None or all(c[p] == code[p] for p in differing) for c in holding):
                return condition
    return dict(state)


def summary(result: Improvement) -> str:
    """What the improvement changed, in a sentence per kind of change."""
    parts = []
    what = "Settings" if result.settings else "Keys"
    join = "; " if result.settings else ", "
    if result.added:
        parts.append(("Values added: " if result.settings else "Keys added: ") + ", ".join(result.added) + ".")
    if result.corrected:
        parts.append(f"{what} corrected: " + join.join(result.corrected) + ".")
    if result.carrier:
        parts.append(f"Carrier: {result.carrier[0]} Hz, duty cycle {round(result.carrier[1] * 100)} %.")
    if result.confirmed:
        parts.append(f"{what} confirmed: " + join.join(result.confirmed) + ".")
    if result.unmatched:
        parts.append("Not possible: " + "; ".join(result.unmatched) + ".")
    if result.same_as:
        parts.append(
            "Recorded under another name than the remote's: "
            + ", ".join(f"{key} (the remote's {other})" for key, other in result.same_as.items())
            + "."
        )
    return " ".join(parts) or "Nothing recorded."
