"""Recording a remote with an infrared receiver: each key's code as received,
and the remote tools/ir2irlingo.py derives from them, as from the captures
tools/ircapture.py writes.

The release zip carries ir2irlingo.py in this directory
(tools/package_homeassistant.py); run from a checkout of the repository, it is
loaded from tools/.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any

from .encoder import Remote
from .identify import MIN_DURATIONS, first_frame

# A code ends at a space this long (µs): longer than the gaps inside air
# conditioner codes, shorter than the gap before a remote repeats its code.
CODE_GAP = 20000
# Receivers report no carrier; nearly all remotes use about 38 kHz, with the
# LED on for half of each period.
FREQUENCY = 38000
DUTYCYCLE = 0.5
# Two presses of a key send the same code when each duration is within this
# of the other's (receivers are a few percent off, and add to marks)
SAME_CODE = 0.25


class RecordError(Exception):
    """The codes recorded make no remote."""


# Sony remotes send a key's code again every 45 ms while it is held, and
# Sony devices act on a code only when it comes more than once (a quick tap
# may send it once or twice): a code whose frame comes again after a gap
# shorter than this (µs) is kept as REPEATS frames, as the remotes' LIRC
# files send it. Other remotes repeat later (RC5 every 114 ms) or send a
# different, short repeat code (NEC) while a key is held, and keep their
# first frame.
REPEAT_GAP = 40000
REPEATS = 3


def _frames(timings: Sequence[int], gap: int) -> list[tuple[list[int], int]]:
    """The frames of timings (marks positive, spaces negative), each with the
    space after it (0 after the last)."""
    frames: list[tuple[list[int], int]] = []
    frame: list[int] = []
    for value in timings:
        mark = value > 0
        if not frame:
            if mark:
                frame.append(value)
            continue
        if len(frame) % 2 == int(mark):
            frame[-1] += abs(value)
        elif not mark and -value >= gap:
            frames.append((frame, -value))
            frame = []
        else:
            frame.append(abs(value))
    if frame:
        if len(frame) % 2 == 0:
            frame.pop()
        frames.append((frame, 0))
    return frames


def received_code(timings: Sequence[int]) -> list[int] | None:
    """The durations of a received code, or None when it is too short to be a
    key's code, e.g. a repeat code of a held key: its first frame, and for a
    remote that repeats it at once (Sony) REPEATS frames with the gaps between
    them, however long the key was held."""
    durations = first_frame(timings, CODE_GAP)
    if len(durations) < MIN_DURATIONS:
        return None
    frames = _frames(timings, CODE_GAP)
    start = next((i for i, (frame, _) in enumerate(frames) if frame == durations), None)
    if start is None:
        return durations
    if start + 1 >= len(frames):
        return durations
    gap = frames[start][1]
    if gap >= REPEAT_GAP or not _alike(frames[start + 1][0], durations):
        return durations
    return repeated(durations, REPEATS, gap)


def _alike(first: Sequence[int], second: Sequence[int]) -> bool:
    """Whether two frames of one press are the same code, a receiver's
    glitch in a duration or two aside."""
    if len(first) != len(second):
        return False
    agree = sum(abs(a - b) <= SAME_CODE * max(a, b) for a, b in zip(first, second, strict=True))
    return agree >= 0.9 * len(first)


def repeated(frame: Sequence[int], count: int, gap: int) -> list[int]:
    """A frame sent count times, with gap (µs) between them."""
    return ([*frame, gap] * count)[:-1]


def same_key(first: Sequence[int], second: Sequence[int]) -> bool:
    """Whether two received codes are of the same key: the same frame, sent
    once or repeated (a quick tap on a Sony remote may send it only once)."""
    return same_code(split_repeats(first)[0], split_repeats(second)[0])


def fuller(first: Sequence[int], second: Sequence[int]) -> list[int]:
    """Of two codes of the same key, the one with its repeats, if any."""
    return list(second if split_repeats(second)[1] > split_repeats(first)[1] else first)


def split_repeats(durations: Sequence[int]) -> tuple[list[int], int, int]:
    """A code as received_code gives it: its first frame, how many times it
    is sent, and the gap between them (0 when once)."""
    frame = list(durations)
    for i in range(1, len(durations), 2):
        if durations[i] >= CODE_GAP:
            frame = list(durations[:i])
            break
    count = (len(durations) + 1) // (len(frame) + 1)
    if count < 2 or len(durations) != count * (len(frame) + 1) - 1:
        return list(durations), 1, 0
    return frame, count, durations[len(frame)]


# An air conditioner's code may have pauses this long (µs) between its
# frames, e.g. Daikin's 35 ms; it sends one code per press, without repeats.
SETTINGS_GAP = 100000


def received_settings(timings: Sequence[int]) -> list[int] | None:
    """The durations of a code an air conditioner's remote sent, frames and
    pauses between them, or None when it is too short."""
    durations = first_frame(timings, SETTINGS_GAP, None)
    return durations if len(durations) >= MIN_DURATIONS else None


def same_code(first: Sequence[int], second: Sequence[int]) -> bool:
    """Whether two received codes are the same code."""
    return len(first) == len(second) and all(
        abs(a - b) <= SAME_CODE * max(a, b) for a, b in zip(first, second, strict=True)
    )


def captures_text(
    codes: Sequence[tuple[str, Sequence[int]]],
    header: str,
    frequency: int = FREQUENCY,
    toggles: Mapping[str, Sequence[int]] | None = None,
    measured: tuple[int, float] | None = None,
) -> str:
    """The codes as a capture file in tools/ircapture.py's format; a key's code
    on the other presses of a remote with a toggle bit follows its code, marked
    "toggled". measured is the carrier frequency and duty cycle measured, if
    any."""
    extra: dict[str, Any] = {"frequency": frequency}
    if measured is not None:
        extra |= {"measured_frequency": measured[0], "measured_dutycycle": measured[1]}
    lines = [f"# {header}"]
    for key, durations in codes:
        lines.append(json.dumps({"features": {"key": key}, "durations": list(durations)} | extra))
        if toggles and key in toggles:
            line = {"features": {"key": key}, "durations": list(toggles[key])} | extra | {"toggled": True}
            lines.append(json.dumps(line))
    return "\n".join(lines) + "\n"


@dataclass
class Recording:
    """A remote recorded key by key, as its capture file has it."""

    header: str
    codes: list[tuple[str, list[int]]] = field(default_factory=list)
    toggles: dict[str, list[int]] = field(default_factory=dict)
    frequency: int = FREQUENCY
    measured: tuple[int, float] | None = None

    def key_names(self) -> list[str]:
        """The keys, in their order."""
        return [key for key, _ in self.codes]

    def text(self) -> str:
        """The capture file."""
        return captures_text(self.codes, self.header, self.frequency, self.toggles, self.measured)


def parse_captures(text: str) -> Recording:
    """A capture file of keys, as captures_text writes it; raises RecordError
    when it has captures of other features, e.g. of an air conditioner."""
    recording = Recording(header="")
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            recording.header = recording.header or line[1:].strip()
            continue
        try:
            data = json.loads(line)
            features = data["features"]
            durations = [int(d) for d in data["durations"]]
        except (ValueError, KeyError, TypeError) as err:
            raise RecordError(f"a line of the captures cannot be read: {err}") from err
        if not isinstance(features, dict) or list(features) != ["key"]:
            raise RecordError("the captures are not of keys")
        key = str(features["key"])
        recording.frequency = int(data.get("frequency", recording.frequency))
        if "measured_frequency" in data:
            recording.measured = (int(data["measured_frequency"]), float(data.get("measured_dutycycle", DUTYCYCLE)))
        if data.get("toggled") is True:
            recording.toggles[key] = durations
        elif key not in recording.key_names():
            recording.codes.append((key, durations))
    if not recording.codes:
        raise RecordError("the captures have no keys")
    return recording


# The features of an air conditioner's settings, in the order recorded
SETTINGS = ("power", "mode", "temperature", "fan")


@dataclass
class SettingsRecording:
    """An air conditioner's remote recorded setting by setting: each code
    with the settings its remote showed (power, mode, temperature, fan)."""

    header: str
    states: list[tuple[dict[str, str], list[int]]] = field(default_factory=list)
    frequency: int = FREQUENCY
    measured: tuple[int, float] | None = None

    def text(self) -> str:
        """The capture file."""
        extra: dict[str, Any] = {"frequency": self.frequency}
        if self.measured is not None:
            extra |= {"measured_frequency": self.measured[0], "measured_dutycycle": self.measured[1]}
        lines = [f"# {self.header}"]
        lines += [json.dumps({"features": state, "durations": list(code)} | extra) for state, code in self.states]
        return "\n".join(lines) + "\n"

    def put(self, state: dict[str, str], code: list[int]) -> None:
        """Keep the code of these settings, in place of one recorded before."""
        self.states = [(s, c) for s, c in self.states if s != state]
        self.states.append((dict(state), list(code)))


def is_settings(text: str) -> bool:
    """Whether a capture file has an air conditioner's settings, not keys."""
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            try:
                features = json.loads(line).get("features")
            except (ValueError, AttributeError):
                return False
            return isinstance(features, dict) and list(features) != ["key"]
    return False


def parse_settings(text: str) -> SettingsRecording:
    """A capture file of an air conditioner's settings, as
    SettingsRecording.text writes it."""
    recording = SettingsRecording(header="")
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            recording.header = recording.header or line[1:].strip()
            continue
        try:
            data = json.loads(line)
            features = {str(k): str(v) for k, v in data["features"].items()}
            durations = [int(d) for d in data["durations"]]
        except (ValueError, KeyError, TypeError, AttributeError) as err:
            raise RecordError(f"a line of the captures cannot be read: {err}") from err
        if "key" in features:
            raise RecordError("the captures are of keys, not settings")
        recording.frequency = int(data.get("frequency", recording.frequency))
        if "measured_frequency" in data:
            recording.measured = (int(data["measured_frequency"]), float(data.get("measured_dutycycle", DUTYCYCLE)))
        recording.put(features, durations)
    if not recording.states:
        raise RecordError("the captures have no settings")
    return recording


def describe(state: Mapping[str, str]) -> str:
    """Settings as a remote's display shows them, e.g. HEAT, 22 °C, fan AUTO."""
    if state.get("power") == "OFF":
        return "off"
    parts = []
    if "mode" in state:
        parts.append(state["mode"])
    if "temperature" in state:
        parts.append(f"{state['temperature']} °C")
    if "fan" in state:
        parts.append(f"fan {state['fan']}")
    parts += [f"{name} {value}" for name, value in state.items() if name not in SETTINGS]
    return ", ".join(parts)


def derive_settings_remote(
    states: Sequence[tuple[Mapping[str, str], Sequence[int]]],
    description: str,
    frequency: int = FREQUENCY,
    dutycycle: float = DUTYCYCLE,
) -> str:
    """The remote file of an air conditioner's recorded settings, as
    ir2irlingo writes it: one feature per setting, each code the overlay of
    the settings' values, as the climate entity sends them. Codes it cannot
    explain are sent as recorded. Raises RecordError when the remote does
    not send each code's durations within ir2irlingo's tolerance."""
    ir2irlingo = _ir2irlingo()
    captures = [
        {
            "features": {name: state[name] for name in sorted(state, key=_setting_order)},
            "durations": list(durations),
            "frequency": frequency,
            "where": describe(state),
        }
        for state, durations in states
    ]
    remote: dict[str, Any] | None = None
    error = ""
    for fallback in (False, True):
        try:
            remote, failures = ir2irlingo.build_remote(captures, description, dutycycle, fallback=fallback)
        except ir2irlingo.Ir2IrlingoError as err:
            remote, error = None, str(err)
            continue
        if not failures:
            break
        settings = "; ".join(capture["where"] for capture, _, _ in failures[:5])
        remote, error = None, f"the remote does not send the codes of {settings}"
    if remote is None:
        raise RecordError(error)
    missed = ir2irlingo.check_remote(remote, captures)
    if missed:
        settings = "; ".join(capture["where"] for capture in missed[:5])
        raise RecordError(f"the remote does not send the durations of {settings}")
    ordered: dict[str, Any] = {"description": remote.pop("description"), "types": ["climate"]}
    ordered.update(remote)
    return ir2irlingo.to_json(ordered) + "\n"


def _setting_order(name: str) -> tuple[int, str]:
    return (SETTINGS.index(name) if name in SETTINGS else len(SETTINGS), name)


def derive_remote(
    codes: Sequence[tuple[str, Sequence[int]]],
    description: str,
    types: list[str],
    frequency: int = FREQUENCY,
    toggles: Mapping[str, Sequence[int]] | None = None,
    dutycycle: float = DUTYCYCLE,
) -> str:
    """The remote file of the recorded codes, as ir2irlingo writes it.

    Codes ir2irlingo cannot explain by their features are sent as recorded (its
    fallback), so nearly any keys make a remote. toggles has, for the keys of a
    remote with a toggle bit (RC5, RC6), the code of every other press: they go
    in the remote's toggle section. Raises RecordError when the remote does not
    send each code's durations within ir2irlingo's tolerance."""
    ir2irlingo = _ir2irlingo()
    # Codes sent several times (Sony) are derived from their first frame, then
    # repeated as often as each key's code was
    split = _like_repeated([split_repeats(durations) for _, durations in codes])
    split_toggles = dict(
        zip(
            (toggles or {}).keys(),
            _like_repeated([split_repeats(durations) for durations in (toggles or {}).values()], split),
            strict=True,
        )
    )
    captures = [
        {"features": {"key": key}, "durations": frame, "frequency": frequency, "where": key}
        for (key, _), (frame, _, _) in zip(codes, split, strict=True)
    ]
    captures += [
        {"features": {"key": key}, "durations": frame, "frequency": frequency, "where": key, "toggled": True}
        for key, (frame, _, _) in split_toggles.items()
    ]
    remote: dict[str, Any] | None = None
    error = ""
    for fallback in (False, True):
        try:
            remote, failures = ir2irlingo.build_remote(captures, description, dutycycle, fallback=fallback)
        except ir2irlingo.Ir2IrlingoError as err:
            remote, error = None, str(err)
            continue
        if not failures:
            break
        keys = ", ".join(capture["where"] for capture, _, _ in failures[:5])
        remote, error = None, f"the remote does not send the codes of {keys}"
    if remote is None:
        raise RecordError(error)
    missed = ir2irlingo.check_remote(remote, captures)
    if missed:
        keys = ", ".join(capture["where"] for capture in missed[:5])
        raise RecordError(f"the remote does not send the durations of {keys}")
    repeats = {key: (count, gap) for (key, _), (_, count, gap) in zip(codes, split, strict=True)}
    toggle_repeats = {key: (count, gap) for key, (_, count, gap) in split_toggles.items()}
    if any(count > 1 for count, _ in [*repeats.values(), *toggle_repeats.values()]):
        _repeat(remote, repeats, toggle_repeats)
    ordered: dict[str, Any] = {"description": remote.pop("description"), "types": types}
    ordered.update(remote)
    return ir2irlingo.to_json(ordered) + "\n"


def _like_repeated(
    split: list[tuple[list[int], int, int]], others: Sequence[tuple[list[int], int, int]] = ()
) -> list[tuple[list[int], int, int]]:
    """The codes, those received once that are like a repeated one (as long,
    the same first mark: a quick tap on the same remote) repeated as it is."""
    repeating = [(frame, count, gap) for frame, count, gap in [*split, *others] if count > 1]
    result = []
    for frame, count, gap in split:
        like = next(
            (
                (c, g)
                for f, c, g in repeating
                if count == 1 and len(f) == len(frame) and abs(f[0] - frame[0]) <= SAME_CODE * max(f[0], frame[0])
            ),
            None,
        )
        result.append((frame, *like) if like else (frame, count, gap))
    return result


# Gaps between a code's frames within this of each other share a symbol
GAP_TOLERANCE = 0.1


def _repeat(
    remote: dict[str, Any], repeats: Mapping[str, tuple[int, int]], toggle_repeats: Mapping[str, tuple[int, int]]
) -> None:
    """Make the remote send each key's code as often as repeats says, with
    its gap (µs) between them: the template repeated as often as the most
    repeated code, after a symbol for a gap; each key's overlay repeated as
    often as its code, after a symbol for its gap, the rest blanked out with
    separators."""
    symbols = remote["symboldefinitions"]
    frame = remote["template"]
    trailing = symbols[frame.rstrip("-")[-1]]["space"]
    free = iter(c for c in "GPQRSTUVWXYZghijklmnopqrstuvwxyz" if c not in symbols)
    gap_symbols: list[tuple[int, str]] = []

    def gap_symbol(gap: int) -> str:
        for known, name in gap_symbols:
            if abs(known - gap) <= GAP_TOLERANCE * max(known, gap):
                return name
        name = next(free, None)
        if name is None:
            raise RecordError("too many different gaps between repeated codes")
        symbols[name] = {"mark": 0, "space": max(gap - trailing, 0)}
        gap_symbols.append((gap, name))
        return name

    every = [*repeats.values(), *toggle_repeats.values()]
    most = max(count for count, _ in every)
    gaps = sorted(gap for count, gap in every if count > 1)
    remote["template"] = gap_symbol(gaps[len(gaps) // 2]).join([frame] * most)
    width = len(frame) + 1

    def repeated(overlay: str, count: int, gap: int) -> str:
        if count < 2:
            return overlay
        return gap_symbol(gap).join([overlay.ljust(len(frame))] * count)

    for section, section_repeats in (("features", repeats), ("toggle", toggle_repeats)):
        keys = (remote.get(section) or {}).get("key")
        if not isinstance(keys, dict):
            continue
        for key, overlay in keys.items():
            if isinstance(overlay, str):
                count, gap = section_repeats.get(key, repeats.get(key, (1, 0)))
                sent = repeated(overlay.ljust(len(frame)), count, gap)
                keys[key] = (sent + "-" * (most * width - 1 - len(sent))).rstrip()
    # keys ir2irlingo sends with a code laid over their own, or a template of
    # their own (as recorded), sent as often too
    for override in remote.get("overrides") or []:
        count, gap = repeats.get(override.get("when", {}).get("key"), (1, 0))
        if isinstance(override.get("code"), str):
            override["code"] = repeated(override["code"], count, gap).rstrip()
    for variant in remote.get("variants") or []:
        count, gap = repeats.get(variant.get("when", {}).get("key"), (1, 0))
        if isinstance(variant.get("template"), str) and count > 1:
            variant["template"] = gap_symbol(gap).join([variant["template"]] * count)
    tests = remote.get("tests")
    if tests:
        encoder = Remote({k: v for k, v in remote.items() if k != "tests"}, "recorded")
        for test in tests:
            test["outcome"] = encoder.encode(test["features"])


def _ir2irlingo() -> ModuleType:
    here = Path(__file__).parent / "ir2irlingo.py"
    path = here if here.is_file() else Path(__file__).resolve().parents[2] / "tools" / "ir2irlingo.py"
    spec = importlib.util.spec_from_file_location("irlingo_ir2irlingo", path)
    if spec is None or spec.loader is None:
        raise RecordError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
