#!/usr/bin/env python3
"""Stage the irlingo command's Python package, for pip and pipx: a folder
with pyproject.toml, built into a wheel and sdist with `python -m build`.

usage: package_python.py --version VERSION --out FOLDER

The package holds the command (tools/irlingo_cli.py, as the console script
`irlingo`) and its devices on the network (tools/irlingo_net.py); in
irlingo_ha/, the Home Assistant integration's modules it uses, which need no
Home Assistant (record, identify, share, encoder, raspberry_pi) and
tools/ir2irlingo.py; and in irlingo_data/conf/remotes/, every remote without
its test vectors, minified, with identify.json, the fingerprints of their
codes. irlingo_cli.py finds them next to itself, as on a Raspberry Pi. A
manufacturer's folder with a name Windows keeps for devices (aux) gets an
underscore (aux_), so the package installs on Windows too.
"""

import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parent.parent
INTEGRATION = ROOT / "custom_components" / "irlingo"
REMOTES = ROOT / "conf" / "remotes"
NOTICE = "LICENSE-SmartIR.txt"
MODULES = ("record", "identify", "share", "encoder", "raspberry_pi")
DEPENDENCIES = ("aiohttp>=3.9", "asyncssh>=2.14", "aioesphomeapi>=46.6", "zeroconf>=0.132", "keyring>=24")

PYPROJECT = """\
[build-system]
requires = ["hatchling>=1.24"]
build-backend = "hatchling.build"

[project]
name = "irlingo"
version = "{version}"
description = "Send and receive infrared remote codes, and record remotes, through a Raspberry Pi or an ESPHome device"
readme = "README.md"
license = "MIT"
license-files = ["LICENSE"]
requires-python = ">=3.11"
dependencies = {dependencies}
keywords = ["infrared", "ir", "remote control", "esphome", "raspberry pi", "home assistant"]
classifiers = [
  "Environment :: Console",
  "Operating System :: OS Independent",
  "Programming Language :: Python :: 3",
  "Topic :: Home Automation",
]

[project.urls]
Homepage = "https://mortenmathiasen.github.io/irlingo/"
Documentation = "https://github.com/mortenmathiasen/irlingo/blob/master/doc/cli-remote-devices.md"
Source = "https://github.com/mortenmathiasen/irlingo"

[project.scripts]
irlingo = "irlingo_cli:run"

[tool.hatch.build.targets.wheel]
sources = ["src"]
only-include = ["src"]

[tool.hatch.build.targets.sdist]
only-include = ["src", "README.md", "LICENSE", "pyproject.toml"]
"""

README = """\
# irlingo

The `irlingo` command for Windows, macOS and Linux: send the keys and settings
of {remotes} remotes, receive codes, record a remote and find the remote of a
key pressed, through an infrared emitter and receiver on the network: a
Raspberry Pi with irlingo, or an ESPHome device.

```
pipx install irlingo
irlingo --discover
irlingo --add-device stue esphome://ir-blaster.local
irlingo --device stue --remote sony/RM-ED011 --feature key=KEY_POWER
irlingo --device stue --identify
```

See [the guide](https://github.com/mortenmathiasen/irlingo/blob/master/doc/cli-remote-devices.md)
and [irlingo's site](https://mortenmathiasen.github.io/irlingo/).
"""


def cli_module():
    """tools/irlingo_cli.py, for its folder names."""
    spec = importlib.util.spec_from_file_location("irlingo_cli", ROOT / "tools" / "irlingo_cli.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def identify_module():
    """identify.py of the integration, without Home Assistant."""
    sys.path.insert(0, str(ROOT / "tools"))
    import irlingo_net  # noqa: PLC0415

    return irlingo_net.integration_module("identify")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--version", required=True, help="the version being packaged")
    parser.add_argument("--out", required=True, type=Path, help="the folder to stage the package in")
    args = parser.parse_args()

    out = args.out
    if out.exists():
        shutil.rmtree(out)
    src = out / "src"
    (src / "irlingo_ha").mkdir(parents=True)
    for name in ("irlingo_cli.py", "irlingo_net.py"):
        shutil.copy2(ROOT / "tools" / name, src / name)
    for name in MODULES:
        shutil.copy2(INTEGRATION / f"{name}.py", src / "irlingo_ha" / f"{name}.py")
    # record.py loads it from its own folder
    shutil.copy2(ROOT / "tools" / "ir2irlingo.py", src / "irlingo_ha" / "ir2irlingo.py")

    remotes = src / "irlingo_data" / "conf" / "remotes"
    # a folder Windows has no room for, e.g. aux, goes in aux_
    folder = cli_module().folder
    count = 0
    for path in sorted(REMOTES.glob("*/*.json")):
        remote = json.loads(path.read_text(encoding="utf-8"))
        remote.pop("tests", None)
        target = remotes / folder(path.parent.name, windows=True) / path.name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(remote, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
        count += 1
    # The notice the remotes converted from SmartIR need (MIT license)
    shutil.copy2(REMOTES / NOTICE, remotes / NOTICE)
    identify = identify_module()
    (remotes / identify.INDEX).write_text(
        json.dumps(identify.build_index(remotes), separators=(",", ":")), encoding="utf-8"
    )

    (out / "pyproject.toml").write_text(
        PYPROJECT.format(version=args.version, dependencies=json.dumps(list(DEPENDENCIES))), encoding="utf-8"
    )
    (out / "README.md").write_text(README.format(remotes=count), encoding="utf-8")
    shutil.copy2(ROOT / "LICENSE", out / "LICENSE")
    print(f"{out}: the irlingo package {args.version}, {count} remotes; build it with: python -m build {out}")


if __name__ == "__main__":
    main()
