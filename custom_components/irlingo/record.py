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


def received_code(timings: Sequence[int]) -> list[int] | None:
    """The durations of a received code without its repeats, or None when it is
    too short to be a key's code, e.g. a repeat code of a held key."""
    durations = first_frame(timings, CODE_GAP)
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
    captures = [
        {"features": {"key": key}, "durations": list(durations), "frequency": frequency, "where": key}
        for key, durations in codes
    ]
    captures += [
        {"features": {"key": key}, "durations": list(durations), "frequency": frequency, "where": key, "toggled": True}
        for key, durations in (toggles or {}).items()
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
    ordered: dict[str, Any] = {"description": remote.pop("description"), "types": types}
    ordered.update(remote)
    return ir2irlingo.to_json(ordered) + "\n"


def _ir2irlingo() -> ModuleType:
    here = Path(__file__).parent / "ir2irlingo.py"
    path = here if here.is_file() else Path(__file__).resolve().parents[2] / "tools" / "ir2irlingo.py"
    spec = importlib.util.spec_from_file_location("irlingo_ir2irlingo", path)
    if spec is None or spec.loader is None:
        raise RecordError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
