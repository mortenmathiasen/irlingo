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

from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass, field
import re
from typing import Any

from .encoder import EncodeError, Remote
from .identify import first_frame
from .record import CODE_GAP, DUTYCYCLE, FREQUENCY, Recording, same_code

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
    match = CARRIER.search(recording.header)
    if match:
        frequency, dutycycle = int(match.group(1)), int(match.group(2)) / 100
        old_frequency = remote.frequency or FREQUENCY
        old_dutycycle = data.get("dutycycle", DUTYCYCLE)
        old_dutycycle = old_dutycycle if isinstance(old_dutycycle, (int, float)) else DUTYCYCLE
        if abs(frequency - old_frequency) >= FREQUENCY_CHANGE or abs(dutycycle - old_dutycycle) >= DUTYCYCLE_CHANGE:
            new["frequency"], new["dutycycle"] = frequency, round(dutycycle, 2)
            result.carrier = (frequency, round(dutycycle, 2))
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


def summary(result: Improvement) -> str:
    """What the improvement changed, in a sentence per kind of change."""
    parts = []
    if result.added:
        parts.append("Keys added: " + ", ".join(result.added) + ".")
    if result.corrected:
        parts.append("Keys corrected: " + ", ".join(result.corrected) + ".")
    if result.carrier:
        parts.append(f"Carrier: {result.carrier[0]} Hz, duty cycle {round(result.carrier[1] * 100)} %.")
    if result.confirmed:
        parts.append("Keys confirmed: " + ", ".join(result.confirmed) + ".")
    if result.same_as:
        parts.append(
            "Recorded under another name than the remote's: "
            + ", ".join(f"{key} (the remote's {other})" for key, other in result.same_as.items())
            + "."
        )
    return " ".join(parts) or "Nothing recorded."
