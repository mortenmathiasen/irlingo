"""irlingo's remotes: finding and loading them.

The integration released for HACS carries the remotes in its remotes/
directory. Run from a checkout of the repository, it uses conf/remotes.
These functions do file I/O: call them in an executor.
"""

from __future__ import annotations

import json
from pathlib import Path

from .const import DEVICE_TYPES
from .encoder import EncodeError, Remote


def remotes_dir() -> Path:
    """The directory with a subdirectory of remotes per manufacturer."""
    bundled = Path(__file__).parent / "remotes"
    if bundled.is_dir():
        return bundled
    return Path(__file__).resolve().parents[2] / "conf" / "remotes"


# Written into the remotes directory by tools/package_homeassistant.py: the
# types of every remote, so that choosing by type does not read every remote
INDEX = "index.json"


def remote_types() -> dict[str, list[str]]:
    """The types of device each remote controls, by "manufacturer/remote" name:
    its "types", or "other" when it has none. Taken from the index where it has
    them; remotes added to the directory since are read."""
    index = remotes_dir() / INDEX
    types: dict[str, list[str]] = {}
    if index.is_file():
        types = json.loads(index.read_text(encoding="utf-8"))["types"]
    for path in remotes_dir().glob("*/*.json"):
        name = f"{path.parent.name}/{path.stem}"
        if name not in types:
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
    names = (path.name for path in remotes_dir().iterdir() if path.is_dir())
    if device_type is not None:
        with_type = {name.split("/", 1)[0] for name, types in remote_types().items() if device_type in types}
        names = (name for name in names if name in with_type)
    return sorted(names, key=str.casefold)


def remotes_of(manufacturer: str, device_type: str | None = None) -> list[str]:
    """A manufacturer's remotes, of this type if given, as "manufacturer/remote"
    names, sorted."""
    directory = remotes_dir() / manufacturer
    if not _is_safe_name(manufacturer) or not directory.is_dir():
        return []
    names = [f"{manufacturer}/{path.stem}" for path in directory.glob("*.json")]
    if device_type is not None:
        types = remote_types()
        names = [name for name in names if device_type in types.get(name, ["other"])]
    return sorted(names, key=str.casefold)


def load_remote(name: str) -> Remote:
    """A remote by its "manufacturer/remote" name."""
    parts = name.split("/")
    if len(parts) != 2 or not all(_is_safe_name(part) for part in parts):
        raise EncodeError(f"Invalid remote name {name}")
    path = remotes_dir() / parts[0] / f"{parts[1]}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        raise EncodeError(f"Cannot read remote {name}: {err}") from err
    data.pop("tests", None)
    return Remote(data, name)


def _is_safe_name(part: str) -> bool:
    return bool(part) and part not in (".", "..") and "/" not in part and "\\" not in part
