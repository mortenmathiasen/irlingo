"""irlingo's remotes: finding, loading and saving them.

The integration released for HACS carries the remotes in its remotes/
directory. Run from a checkout of the repository, it uses conf/remotes.
Remotes of the user's own, e.g. recorded with a receiver, are in
config/irlingo/remotes/, which updates of the integration leave alone; a
remote there takes the place of a bundled one of the same name.
These functions do file I/O: call them in an executor.
"""

from __future__ import annotations

from collections import Counter
import functools
import json
from pathlib import Path
import time
from typing import Any

from .const import DEVICE_TYPES
from .encoder import EncodeError, Remote

# Below Home Assistant's configuration directory
OWN_DIR = "irlingo"

_own_dir: Path | None = None


def set_config_dir(config_dir: str | Path) -> None:
    """Find the user's own remotes below Home Assistant's configuration directory."""
    global _own_dir  # noqa: PLW0603
    _own_dir = Path(config_dir) / OWN_DIR


def remotes_dir() -> Path:
    """The directory with a subdirectory of remotes per manufacturer."""
    bundled = Path(__file__).parent / "remotes"
    if bundled.is_dir():
        return bundled
    return Path(__file__).resolve().parents[2] / "conf" / "remotes"


def own_remotes_dir() -> Path | None:
    """The directory of the user's own remotes, if known."""
    return None if _own_dir is None else _own_dir / "remotes"


def own_captures_dir() -> Path | None:
    """The directory of the captures the user's remotes were recorded from."""
    return None if _own_dir is None else _own_dir / "captures"


def remote_dirs() -> list[Path]:
    """The directories to look for remotes in, the user's own first."""
    own = own_remotes_dir()
    return [own, remotes_dir()] if own is not None and own.is_dir() else [remotes_dir()]


# Written into the remotes directory by tools/package_homeassistant.py: the
# types of every remote, so that choosing by type does not read every remote
INDEX = "index.json"


def remote_types() -> dict[str, list[str]]:
    """The types of device each remote controls, by "manufacturer/remote" name:
    its "types", or "other" when it has none. Taken from the index where it has
    them; remotes added to the directories since are read."""
    types: dict[str, list[str]] = {}
    index = remotes_dir() / INDEX
    if index.is_file():
        types = json.loads(index.read_text(encoding="utf-8"))["types"]
    for directory in reversed(remote_dirs()):  # the user's own last: they win
        for path in directory.glob("*/*.json"):
            name = f"{path.parent.name}/{path.stem}"
            if name not in types or directory != remotes_dir():
                types[name] = _types_of(path)
    return types


def _types_of(path: Path) -> list[str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ["other"]
    value = data.get("types") if isinstance(data, dict) else None
    return value if isinstance(value, list) and value else ["other"]


def device_types() -> list[str]:
    """The types some remote controls."""
    found = {device_type for types in remote_types().values() for device_type in types}
    return [device_type for device_type in DEVICE_TYPES if device_type in found]


def manufacturers(device_type: str | None = None) -> list[str]:
    """The manufacturers that have remotes, of this type if given, sorted."""
    names = {path.name for directory in remote_dirs() for path in directory.iterdir() if path.is_dir()}
    if device_type is not None:
        with_type = {name.split("/", 1)[0] for name, types in remote_types().items() if device_type in types}
        names &= with_type
    return sorted(names, key=str.casefold)


def remotes_of(manufacturer: str, device_type: str | None = None) -> list[str]:
    """A manufacturer's remotes, of this type if given, as "manufacturer/remote"
    names, sorted."""
    if not _is_safe_name(manufacturer):
        return []
    names = {
        f"{manufacturer}/{path.stem}"
        for directory in remote_dirs()
        if (directory / manufacturer).is_dir()
        for path in (directory / manufacturer).glob("*.json")
    }
    if device_type is not None:
        types = remote_types()
        names = {name for name in names if device_type in types.get(name, ["other"])}
    return sorted(names, key=str.casefold)


def manufacturer_carrier(manufacturer: str, frequency: int, dutycycle: float) -> tuple[int, float, int]:
    """The carrier frequency, to the kHz, and the duty cycle most of a
    manufacturer's remotes use, and how many remotes it has; the values
    given when it has none."""
    frequencies: Counter[int] = Counter()
    dutycycles: Counter[float] = Counter()
    for name in remotes_of(manufacturer):
        path = remote_path(name)
        try:
            data = json.loads(path.read_text()) if path else None
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        value = data.get("frequency")
        if isinstance(value, (int, float)) and value > 0:
            frequencies[round(value / 1000) * 1000] += 1
        value = data.get("dutycycle")
        if isinstance(value, (int, float)) and 0 < value < 1:
            dutycycles[round(value, 2)] += 1
    if frequencies:
        frequency = frequencies.most_common(1)[0][0]
    if dutycycles:
        dutycycle = dutycycles.most_common(1)[0][0]
    return frequency, dutycycle, sum(frequencies.values())


def remote_path(name: str) -> Path | None:
    """The file of a remote by its "manufacturer/remote" name, the user's own
    first, or None if there is none."""
    parts = name.split("/")
    if len(parts) != 2 or not all(_is_safe_name(part) for part in parts):
        return None
    for directory in remote_dirs():
        path = directory / parts[0] / f"{parts[1]}.json"
        if path.is_file():
            return path
    return None


def load_remote(name: str) -> Remote:
    """A remote by its "manufacturer/remote" name."""
    parts = name.split("/")
    if len(parts) != 2 or not all(_is_safe_name(part) for part in parts):
        raise EncodeError(f"Invalid remote name {name}")
    path = remote_path(name) or remotes_dir() / parts[0] / f"{parts[1]}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        raise EncodeError(f"Cannot read remote {name}: {err}") from err
    data.pop("tests", None)
    return Remote(data, name)


def save_own_remote(name: str, text: str, captures: str) -> tuple[Path, Path]:
    """Save a remote of the user's own, and the captures it was made from, as
    tools/ircapture.py writes them; returns both files."""
    own, captures_dir = own_remotes_dir(), own_captures_dir()
    manufacturer, model = name.split("/")
    if own is None or captures_dir is None or not (_is_safe_name(manufacturer) and _is_safe_name(model)):
        raise EncodeError(f"Cannot save remote {name}")
    path = own / manufacturer / f"{model}.json"
    capture_path = captures_dir / manufacturer / f"{model}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    capture_path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    capture_path.write_text(captures, encoding="utf-8")
    return path, capture_path


def own_recording(name: str) -> tuple[Path, Path] | None:
    """The files of a remote of the user's own made from captures, e.g.
    recorded in Home Assistant: the remote and its captures; None for others."""
    own, captures_dir = own_remotes_dir(), own_captures_dir()
    parts = name.split("/")
    if own is None or captures_dir is None or len(parts) != 2 or not all(_is_safe_name(p) for p in parts):
        return None
    path = own / parts[0] / f"{parts[1]}.json"
    capture_path = captures_dir / parts[0] / f"{parts[1]}.jsonl"
    return (path, capture_path) if path.is_file() and capture_path.is_file() else None


def delete_own_recording(name: str) -> Path | None:
    """Move a recorded remote's files to irlingo/deleted/<manufacturer>, where
    they can be restored by hand; the folder, or None if there were none."""
    paths = own_recording(name)
    if paths is None or _own_dir is None:
        return None
    manufacturer = name.split("/")[0]
    folder = _own_dir / "deleted" / manufacturer
    folder.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for path in paths:
        path.rename(folder / f"{path.stem}-{stamp}{path.suffix}")
    return folder


def climate_remotes() -> list[tuple[str, dict[str, Any]]]:
    """irlingo's air conditioner remotes, not the user's own: name and file."""
    found = []
    types = remote_types()
    for path in sorted(remotes_dir().glob("*/*.json")):
        name = f"{path.parent.name}/{path.stem}"
        if "climate" not in types.get(name, []):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and isinstance(data.get("features"), dict) and "mode" in data["features"]:
            found.append((name, data))
    return found


@functools.cache
@functools.cache
def has_keys(name: str) -> bool:
    """Whether one of irlingo's remotes has keys or an air conditioner's
    settings, so it can be improved. Kept: Home Assistant asks in its event
    loop, after async_setup asked in the executor."""
    path = bundled_remote_path(name)
    if path is None:
        return False
    try:
        features = json.loads(path.read_text(encoding="utf-8")).get("features")
    except (OSError, ValueError, AttributeError):
        return False
    return isinstance(features, dict) and (isinstance(features.get("key"), dict) or "mode" in features)


def bundled_remote_path(name: str) -> Path | None:
    """The file of one of irlingo's remotes, not the user's own, or None."""
    parts = name.split("/")
    if len(parts) != 2 or not all(_is_safe_name(part) for part in parts):
        return None
    path = remotes_dir() / parts[0] / f"{parts[1]}.json"
    return path if path.is_file() else None


def _improvement_paths(name: str) -> tuple[Path, Path] | None:
    """Where an improvement of one of irlingo's remotes is kept: the improved
    remote among the user's own, taking the place of irlingo's, and the keys
    recorded for it in irlingo/improvements."""
    parts = name.split("/")
    own = own_remotes_dir()
    if own is None or _own_dir is None or len(parts) != 2 or not all(_is_safe_name(p) for p in parts):
        return None
    return own / parts[0] / f"{parts[1]}.json", _own_dir / "improvements" / parts[0] / f"{parts[1]}.jsonl"


def improvement(name: str) -> str | None:
    """The capture file of the keys recorded to improve one of irlingo's
    remotes, or None if it was not improved."""
    paths = _improvement_paths(name)
    if paths is None or not paths[1].is_file():
        return None
    return paths[1].read_text(encoding="utf-8")


def save_improvement(name: str, text: str | None, captures: str) -> None:
    """Keep the recording improving one of irlingo's remotes, and the improved
    remote in place of irlingo's; with no improved remote (keys confirmed
    only), irlingo's is used."""
    paths = _improvement_paths(name)
    if paths is None:
        raise EncodeError(f"Cannot save remote {name}")
    remote_path, capture_path = paths
    capture_path.parent.mkdir(parents=True, exist_ok=True)
    capture_path.write_text(captures, encoding="utf-8")
    if text is None:
        remote_path.unlink(missing_ok=True)
        return
    remote_path.parent.mkdir(parents=True, exist_ok=True)
    remote_path.write_text(text, encoding="utf-8")


def is_improved(name: str) -> bool:
    """Whether an improved remote takes the place of irlingo's."""
    paths = _improvement_paths(name)
    return paths is not None and paths[0].is_file() and paths[1].is_file()


def undo_improvement(name: str) -> Path | None:
    """Move an improved remote and its recording to irlingo/deleted/<manufacturer>,
    so that irlingo's remote is used again; the folder, or None if there were none."""
    paths = _improvement_paths(name)
    if paths is None or _own_dir is None or not paths[1].is_file():
        return None
    folder = _own_dir / "deleted" / name.split("/")[0]
    folder.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for path, kind in zip(paths, ("improved", "improvement"), strict=True):
        if path.is_file():
            path.rename(folder / f"{path.stem}-{kind}-{stamp}{path.suffix}")
    return folder


def _is_safe_name(part: str) -> bool:
    return bool(part) and part not in (".", "..") and "/" not in part and "\\" not in part
