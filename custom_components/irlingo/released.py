"""Finding a remote of irlingo's own that sends the same codes as a remote
recorded in Home Assistant, e.g. once the recorded remote was shared and a
release has it: the recorded one can then be replaced by it."""

from __future__ import annotations

from collections.abc import Sequence

from .encoder import EncodeError
from .identify import load_matcher
from .record import received_code, same_code, split_repeats
from .remotes import load_remote, remotes_dir


def find_released(codes: Sequence[tuple[str, Sequence[int]]]) -> tuple[str, dict[str, str]] | None:
    """irlingo's remote sending every recorded key's code, and which of its
    keys sends each recorded one; None when there is none."""
    if not codes:
        return None
    matcher = load_matcher([remotes_dir()])
    candidates: dict[str, dict[str, str]] | None = None
    for key, durations in codes:
        timings = [d if i % 2 == 0 else -d for i, d in enumerate(durations)]
        found: dict[str, dict[str, str]] = {}
        for name, number in matcher.match(timings):
            if number is None or (candidates is not None and name not in candidates):
                continue
            try:
                remote = load_remote(name)
                released_key = list(remote.features["key"])[number]
                sent = received_code(remote.timings(remote.encode({"key": released_key})))
            except (EncodeError, KeyError, IndexError):
                continue
            # the same frame, however often each sends it (recorded before 4.0: once)
            if sent is None or not same_code(split_repeats(sent)[0], split_repeats(durations)[0]):
                continue
            mapping = dict((candidates or {}).get(name, {}))
            if released_key in mapping.values():
                continue
            mapping[key] = released_key
            found.setdefault(name, mapping)
        candidates = found
        if not candidates:
            return None

    def rank(name: str) -> tuple[int, int, str]:
        # the same key names first, then the remote with the fewest other keys
        same = sum(key.casefold() == released.casefold() for key, released in candidates[name].items())
        try:
            size = len(load_remote(name).features["key"])
        except (EncodeError, KeyError):
            size = 10**6
        return (-same, size, name)

    name = min(candidates, key=rank)
    return name, candidates[name]
