#!/usr/bin/env python3
"""Pack the Home Assistant integration for HACS: irlingo-homeassistant.zip.

usage: package_homeassistant.py --version VERSION --out ZIP

The zip holds custom_components/irlingo/ and, in its remotes/ directory, every
remote in conf/remotes without its test vectors, minified; remotes/index.json
with the types of every remote, for choosing remotes by type; and
remotes/identify.json with the fingerprints of their codes, for finding the
remote of a key pressed at an infrared receiver. tools/ir2irlingo.py goes
along, to make a remote recorded with a receiver. HACS installs the
zip of a release into custom_components/irlingo/ (hacs.json: zip_release).
The integration's manifest must have the version being released.
"""

import argparse
import importlib.util
import json
from pathlib import Path
import sys
import types as module_types
import zipfile

ROOT = Path(__file__).resolve().parent.parent
INTEGRATION = ROOT / "custom_components" / "irlingo"
REMOTES = ROOT / "conf" / "remotes"
NOTICE = "LICENSE-SmartIR.txt"


def integration_module(name):
    """A module of the integration that needs no Home Assistant, e.g. identify."""
    package = "irlingo_integration"
    if package not in sys.modules:
        module = module_types.ModuleType(package)
        module.__path__ = [str(INTEGRATION)]
        sys.modules[package] = module
    spec = importlib.util.spec_from_file_location(f"{package}.{name}", INTEGRATION / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--version", required=True, help="the version being released")
    parser.add_argument("--out", required=True, type=Path, help="the zip to write")
    args = parser.parse_args()

    manifest = json.loads((INTEGRATION / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("version") != args.version:
        sys.exit(f"custom_components/irlingo/manifest.json has version {manifest.get('version')}, not {args.version}")

    files = remotes = 0
    with zipfile.ZipFile(args.out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(INTEGRATION.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
                archive.write(path, path.relative_to(INTEGRATION).as_posix())
                files += 1
        # The notice the remotes converted from SmartIR need (MIT license)
        archive.write(REMOTES / NOTICE, f"remotes/{NOTICE}")
        types = {}
        for path in sorted(REMOTES.glob("*/*.json")):
            remote = json.loads(path.read_text(encoding="utf-8"))
            remote.pop("tests", None)
            name = "remotes/" + path.relative_to(REMOTES).as_posix()
            archive.writestr(name, json.dumps(remote, separators=(",", ":"), ensure_ascii=False))
            types[f"{path.parent.name}/{path.stem}"] = remote.get("types") or ["other"]
            remotes += 1
        # custom_components/irlingo/remotes.py reads it (INDEX)
        archive.writestr("remotes/index.json", json.dumps({"types": types}, separators=(",", ":")))
        # custom_components/irlingo/identify.py reads it (INDEX)
        identify = integration_module("identify")
        archive.writestr(f"remotes/{identify.INDEX}", json.dumps(identify.build_index(REMOTES), separators=(",", ":")))
        # custom_components/irlingo/record.py loads it
        archive.write(ROOT / "tools" / "ir2irlingo.py", "ir2irlingo.py")
    print(f"{args.out}: {files} integration files, {remotes} remotes")


if __name__ == "__main__":
    main()
