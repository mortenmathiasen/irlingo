"""Which remote sent a code: fingerprints of the codes of every remote, and
the remotes whose fingerprints match a received code.

A fingerprint ignores the exact durations, which a receiver changes: marks
and spaces are each grouped into durations that differ by less than RATIO, and
the code becomes the rank of each duration's group, e.g. NEC's long header
mark, short bit marks, long and short spaces. Receivers lengthen marks and
shorten spaces a little, but keep that order. The fingerprint is a hash of
the ranks of the code's first frame, up to the first long gap:

- a remote with keys: the whole first frame, one per key, so a key press
  finds the remote and the key;
- an air conditioner: the shape of the frame, its length and which of its
  first HEADER durations are long (more than twice the median mark or space),
  the same for all settings, which change bits all through the code.

tools/package_homeassistant.py writes the fingerprints of all remotes into
remotes/identify.json; remotes added since are fingerprinted when needed.
These functions do file I/O and heavy work: call them in an executor.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
import json
from pathlib import Path
from statistics import median
from typing import Any
import zlib

from .encoder import EncodeError, Remote

# Durations of one group differ by less than this ratio from the next.
RATIO = 1.35
# A space at least this long (µs) ends a frame. Remotes have gaps of any
# length, which receivers stretch and shrink, so a gap near one limit ends a
# frame in some receptions and not in others: codes are fingerprinted with
# both limits, and a gap near one is well clear of the other.
FRAME_GAPS = (6000, 10000)
# Fewer durations than this say too little to identify a remote.
MIN_DURATIONS = 12
# Durations of the header in an air conditioner's fingerprint.
HEADER = 4
# Durations a remote's fingerprint covers at most.
LONGEST = 512

INDEX = "identify.json"


def first_frame(timings: Iterable[int], gap: int = FRAME_GAPS[0], longest: int | None = LONGEST) -> list[int]:
    """The durations of the first frame of a code given as timings (marks
    positive, spaces negative, in µs): from a mark to the last mark before a
    long space. A frame too short to identify anything, such as a lone pulse
    before the code, is skipped. At most longest durations are kept."""
    frames: list[list[int]] = [[]]
    for value in timings:
        frame = frames[-1]
        mark = value > 0
        if not frame and not mark:
            continue  # a space before the frame
        if len(frame) % 2 == int(mark):
            frame[-1] += abs(value)  # two marks or two spaces in a row
            continue
        if not mark and abs(value) >= gap:
            frames.append([])
            continue
        frame.append(abs(value))
    for frame in frames:
        if len(frame) % 2 == 0 and frame:
            frame.pop()  # a trailing space
    first = next((frame for frame in frames if len(frame) >= MIN_DURATIONS), frames[0])
    return first[:longest]


def _groups(values: Sequence[int]) -> dict[int, int]:
    """The rank of each value's group."""
    rank: dict[int, int] = {}
    group = 0
    previous: int | None = None
    for value in sorted(set(values)):
        if previous is not None and value > previous * RATIO:
            group += 1
        rank[value] = group
        previous = value
    return rank


def fingerprint(durations: Sequence[int]) -> str | None:
    """The fingerprint of a frame's durations, or None when too short."""
    if len(durations) < MIN_DURATIONS:
        return None
    marks = _groups(durations[0::2])
    spaces = _groups(durations[1::2])
    ranks = bytes(min((marks if i % 2 == 0 else spaces)[d], 255) for i, d in enumerate(durations))
    return f"{zlib.crc32(ranks):08x}"


def shape(durations: Sequence[int]) -> str | None:
    """The fingerprint of a frame's shape, or None when too short."""
    if len(durations) < MIN_DURATIONS:
        return None
    medians = (median(durations[0::2]), median(durations[1::2]))
    header = "".join("L" if d > 2 * medians[i % 2] else "s" for i, d in enumerate(durations[:HEADER]))
    return f"{zlib.crc32(f'{len(durations)}:{header}'.encode()):08x}"


def code_fingerprints(timings: Sequence[int]) -> tuple[list[str], list[str]]:
    """A code's fingerprints with each frame limit: of its first frame, and of
    its shape."""
    prints: list[str] = []
    shapes: list[str] = []
    for gap in FRAME_GAPS:
        frame = first_frame(timings, gap)
        for found, value in ((prints, fingerprint(frame)), (shapes, shape(frame))):
            if value is not None and value not in found:
                found.append(value)
    return prints, shapes


def remote_fingerprints(remote: Remote) -> dict[str, Any]:
    """The fingerprints of a remote's codes: "keys", one entry per key in the
    order of its keys (several when a toggle bit changes the code, joined by
    "|"; "-" when too short), or "shape" for a remote without keys."""
    features = remote.features
    if "key" in features:
        entries = []
        for key in features["key"]:
            found = []
            for toggled in (False, True) if remote.has_toggle else (False,):
                try:
                    prints, _ = code_fingerprints(remote.timings(remote.encode({"key": key}, toggled)))
                except EncodeError:
                    continue
                found.extend(value for value in prints if value not in found)
            entries.append("|".join(found) or "-")
        return {"keys": " ".join(entries)}
    prints: list[str] = []
    for requested in _settings(features, remote.data.get("variants")):
        try:
            _, shapes = code_fingerprints(remote.timings(remote.encode(requested)))
        except EncodeError:
            continue
        prints.extend(value for value in shapes if value not in prints)
    return {"shape": " ".join(prints)}


def _settings(features: Mapping[str, Mapping[str, str]], variants: Any = None) -> list[dict[str, str]]:
    """Settings to fingerprint an air conditioner with: its template, each
    value of each feature, as some change the length of its code, and the
    settings selecting each variant, e.g. a code of its own for one
    combination of settings."""
    settings: list[dict[str, str]] = [{}]
    for name, values in features.items():
        settings.extend({name: value} for value in values)
    for variant in variants if isinstance(variants, list) else []:
        when = variant.get("when") if isinstance(variant, dict) else None
        if isinstance(when, dict) and when not in settings:
            settings.append(dict(when))
    return settings


def build_index(remotes_dir: Path) -> dict[str, dict[str, Any]]:
    """The fingerprints of every remote in a directory, by "manufacturer/remote"."""
    index: dict[str, dict[str, Any]] = {}
    for path in sorted(remotes_dir.glob("*/*.json")):
        name = f"{path.parent.name}/{path.stem}"
        entry = _fingerprint_file(path, name)
        if entry is not None:
            index[name] = entry
    return index


def _fingerprint_file(path: Path, name: str) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or "features" not in data:
            return None
        data.pop("tests", None)
        return remote_fingerprints(Remote(data, name))
    except (OSError, ValueError, EncodeError):
        return None


class Matcher:
    """Finds remotes by fingerprint, from an index and the remote files."""

    def __init__(self, index: Mapping[str, Mapping[str, Any]]) -> None:
        self._keys: dict[str, list[tuple[str, int]]] = {}
        self._shapes: dict[str, list[str]] = {}
        for name, entry in index.items():
            self.add(name, entry)

    def add(self, name: str, entry: Mapping[str, Any]) -> None:
        """Add a remote's fingerprints."""
        for number, prints in enumerate(entry.get("keys", "").split()):
            for print_ in prints.split("|"):
                if print_ != "-":
                    self._keys.setdefault(print_, []).append((name, number))
        for print_ in entry.get("shape", "").split():
            self._shapes.setdefault(print_, []).append(name)

    def match(self, timings: Sequence[int]) -> list[tuple[str, int | None]]:
        """The remotes that send this code: (name, number of the key) for
        remotes with keys, (name, None) for air conditioners."""
        prints, shapes = code_fingerprints(timings)
        found: list[tuple[str, int | None]] = []
        for value in prints:
            found.extend(hit for hit in self._keys.get(value, []) if hit not in found)
        for value in shapes:
            found.extend((name, None) for name in self._shapes.get(value, []) if (name, None) not in found)
        return found


def load_matcher(directories: Sequence[Path]) -> Matcher:
    """A matcher for the remotes in these directories: the fingerprints from
    each one's index, and of the remotes its index does not have."""
    matcher = Matcher({})
    seen: set[str] = set()
    for directory in directories:
        index_path = directory / INDEX
        index: dict[str, Any] = {}
        if index_path.is_file():
            index = json.loads(index_path.read_text(encoding="utf-8"))
        for path in sorted(directory.glob("*/*.json")):
            name = f"{path.parent.name}/{path.stem}"
            if name in seen:
                continue  # an earlier directory's remote of the same name
            seen.add(name)
            entry = index.get(name)
            if entry is None:
                entry = _fingerprint_file(path, name)
            if entry is not None:
                matcher.add(name, entry)
    return matcher
