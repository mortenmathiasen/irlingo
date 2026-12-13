"""Recording a remote with an infrared receiver: each key's code as received,
and the remote tools/ir2irlingo.py derives from them, as from the captures
tools/ircapture.py writes.

The release zip carries ir2irlingo.py in this directory
(tools/package_homeassistant.py); run from a checkout of the repository, it is
loaded from tools/.
"""

from __future__ import annotations

from collections.abc import Sequence
import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any

from .identify import MIN_DURATIONS, first_frame

# A code ends at a space this long (µs): longer than the gaps inside air
# conditioner codes, shorter than the gap before a remote repeats its code.
CODE_GAP = 20000
# Receivers report no carrier; nearly all remotes use about 38 kHz.
FREQUENCY = 38000


class RecordError(Exception):
    """The codes recorded make no remote."""


def received_code(timings: Sequence[int]) -> list[int] | None:
    """The durations of a received code without its repeats, or None when it is
    too short to be a key's code, e.g. a repeat code of a held key."""
    durations = first_frame(timings, CODE_GAP)
    return durations if len(durations) >= MIN_DURATIONS else None


def captures_text(codes: Sequence[tuple[str, Sequence[int]]], header: str) -> str:
    """The codes as a capture file in tools/ircapture.py's format."""
    lines = [f"# {header}"]
    lines.extend(
        json.dumps({"features": {"key": key}, "durations": list(durations), "frequency": FREQUENCY})
        for key, durations in codes
    )
    return "\n".join(lines) + "\n"


def derive_remote(codes: Sequence[tuple[str, Sequence[int]]], description: str, types: list[str]) -> str:
    """The remote file of the recorded codes, as ir2irlingo writes it. Codes
    ir2irlingo cannot explain by their features are sent as recorded (its
    fallback), so nearly any keys make a remote. Raises RecordError when the
    remote does not send each code's durations within ir2irlingo's tolerance."""
    ir2irlingo = _ir2irlingo()
    captures = [
        {"features": {"key": key}, "durations": list(durations), "frequency": FREQUENCY, "where": key}
        for key, durations in codes
    ]
    remote: dict[str, Any] | None = None
    error = ""
    for fallback in (False, True):
        try:
            remote, failures = ir2irlingo.build_remote(captures, description, fallback=fallback)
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
