#!/usr/bin/env python3
"""Write identify.json, the fingerprints of every remote's codes, for finding
a remote by a code it sends: in Home Assistant (tools/package_homeassistant.py
puts it in the zip) and with `irlingo --identify`, which would otherwise
fingerprint every installed remote at each start.

  tools/identify_index.py conf/remotes build/identify.json
"""

import importlib
import json
from pathlib import Path
import sys
import types

INTEGRATION = Path(__file__).resolve().parent.parent / "custom_components" / "irlingo"


def main(argv):
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    package = types.ModuleType("irlingo_ha")
    package.__path__ = [str(INTEGRATION)]
    sys.modules["irlingo_ha"] = package
    identify = importlib.import_module("irlingo_ha.identify")
    index = identify.build_index(Path(argv[1]))
    Path(argv[2]).write_text(json.dumps(index, separators=(",", ":")), encoding="utf-8")
    print(f"{len(index)} remotes fingerprinted in {argv[2]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
