"""Derive irlingo remotes for the LG, Haier Tundra, TCL112 and Whirlpool air
conditioner protocols of infrared-protocols (MIT), the library behind Home
Assistant's infrared integrations.

usage: PYTHONPATH=INFRARED_PROTOCOLS_CHECKOUT python3 tools/infrared_protocols/derive.py
           [--combinations DIR]

Writes the remotes into conf/remotes, compares the codes of every combination of
feature values with the library's (every one must be identical, timings
included) and adds test vectors: the library's captures from real remotes, the
remote's default setting and every single change of it. With --combinations,
every combination's features and code are also written to DIR as JSON lines,
e.g. to compare them with tests/encode_remote.
"""

import argparse
import importlib.util
import itertools
import json
import os
import sys

from infrared_protocols.commands import haier_tundra as H, lg_ac as L, tcl112 as T, whirlpool as W

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))

SOURCE = "infrared-protocols 10.9.0 (MIT, github.com/home-assistant-libs/infrared-protocols)"


class Frame:
    """A code made of whole bytes, with the symbol positions of each bit."""

    def __init__(self, parts, lsb):
        # parts: list of (prefix symbols, number of bytes, suffix symbols)
        self.lsb = lsb
        self.chars = []
        self.bitpos = []  # bitpos[byte][bit value index 0..7] = char position
        for prefix, count, suffix in parts:
            self.chars += list(prefix)
            for b in range(count):
                if b:
                    self.chars.append("-")
                positions = {}
                for i in range(8):
                    bit = i if lsb else 7 - i
                    positions[bit] = len(self.chars)
                    self.chars.append("0")
                self.bitpos.append(positions)
            self.chars += list(suffix)

    def set(self, chars, byte, mask, value):
        for bit in range(8):
            if mask >> bit & 1:
                chars[self.bitpos[byte][bit]] = "1" if value >> bit & 1 else "0"

    def template(self, values):
        chars = list(self.chars)
        for byte, value in enumerate(values):
            self.set(chars, byte, 0xFF, value)
        return "".join(chars)

    def overlay(self, *fields):
        """fields: (byte, mask, value); a code with spaces elsewhere."""
        chars = [" "] * len(self.chars)
        for byte, mask, value in fields:
            self.set(chars, byte, mask, value)
        return "".join(chars).rstrip()


def remote(description, frequency, symbols, template, features, overrides=None, variants=None, checksums=None):
    data = {
        "description": description,
        "types": ["climate"],
        "frequency": frequency,
        "dutycycle": 0.5,
        "symboldefinitions": {**symbols, "-": {"mark": 0, "space": 0}},
        "template": template,
        "features": features,
    }
    if overrides:
        data["overrides"] = overrides
    if variants:
        data["variants"] = variants
    if checksums:
        data["checksums"] = checksums
    return data


def degrees(low, high, step=1):
    value = low
    while value <= high:
        yield value
        value += step


def name(t):
    return str(int(t)) if t == int(t) else str(t)


# --- LG: 28 bits, MSB first, a nibble checksum. Written as 3.5 bytes is awkward,
# so the frame is its 28 bits in 7 nibbles.
def lg():
    def bits(frame):
        return "-".join(format(frame >> (24 - 4 * n) & 0xF, "04b") for n in range(7))

    def frame(mode, temp, fan):
        value = 0x88 << 20 | mode << 12 | temp << 8 | fan << 4
        return value | sum(value >> (4 * i) & 0xF for i in range(1, 7)) & 0xF

    def code(**nibbles):
        # nibble index (0 = first sent) -> 4 bits
        chars = [" "] * (2 + 7 * 5)
        for n, value in nibbles.items():
            n = int(n[1:])
            for i, c in enumerate(format(value, "04b")):
                chars[2 + 5 * n + i] = c
        return "".join(chars).rstrip()

    modes = {"COOL": 0x00, "DRY": 0x01, "FAN": 0x02, "HEAT": 0x04}
    fans = {"AUTO": 0x5, "QUIET": 0x1, "LOW": 0x0, "MEDIUM_LOW": 0x9, "MEDIUM": 0x2, "MEDIUM_HIGH": 0xA, "HIGH": 0x4}
    return remote(
        "LG air conditioners (LG2 protocol: 28 bits). Written from " + SOURCE + ", which Home Assistant's LG Infrared "
        "integration uses; tests 1-4 are its captures from a real remote. Every code also switches the unit on; "
        "DRY always sends 24 degrees and FAN none.",
        38000,
        {
            "H": {"mark": 3200, "space": 9900},
            "0": {"mark": 550, "space": 550},
            "1": {"mark": 550, "space": 1600},
            "E": {"mark": 550, "space": 0},
        },
        "H-" + bits(frame(0x00, 22 - 15, 0x5)) + "-E",
        {
            "power": {"ON": "", "OFF": ""},
            "mode": {k: code(n2=v >> 4, n3=v & 0xF) for k, v in modes.items()},
            "temperature": {str(t): code(n4=t - 15) for t in degrees(16, 30)},
            "fan": {k: code(n5=v) for k, v in fans.items()},
        },
        overrides=[
            {"when": {"mode": "DRY"}, "code": code(n4=24 - 15)},
            {"when": {"mode": "FAN"}, "code": code(n4=0)},
        ],
        variants=[{"when": {"power": "OFF"}, "template": "H-" + bits(0x88C0051) + "-E"}],
        checksums=[{"type": "sum", "unit": "nibble", "from": 0, "to": 5, "at": 6, "bitorder": "msb"}],
    )


# --- Haier Tundra: 14 bytes, MSB first, sum of bytes 0-12.
def haier():
    f = Frame([("AB-", 14, "-E")], lsb=False)
    modes = {"AUTO": 0x0, "COOL": 0x1, "DRY": 0x2, "HEAT": 0x4, "FAN": 0x6}
    fans = {"AUTO": 0x5, "LOW": 0x3, "MEDIUM": 0x2, "HIGH": 0x1}
    template = [0xA6, (22 - 16) << 4 | 2, 0, 0, 0x40, 0x5 << 5, 0, 0x1 << 5, 0, 0, 0, 0, 5, 0]
    return remote(
        "Haier air conditioners with the Tundra protocol (112 bits). Written from " + SOURCE + ". The vertical "
        "louvre swings or stays in the position of the mode; QUIET and TURBO are for COOL and HEAT only. unit B is "
        "for the second unit of a paired installation.",
        38000,
        {
            "A": {"mark": 3100, "space": 3100},
            "B": {"mark": 3100, "space": 4400},
            "0": {"mark": 540, "space": 580},
            "1": {"mark": 540, "space": 1650},
            "E": {"mark": 540, "space": 0},
        },
        f.template(template),
        {
            "power": {"ON": "", "OFF": ""},
            "mode": {k: f.overlay((7, 0xFF, v << 5), (1, 0x0F, 10 if k == "HEAT" else 2)) for k, v in modes.items()},
            "temperature": {str(t): f.overlay((1, 0xF0, (t - 16) << 4)) for t in degrees(16, 30)},
            "fan": {k: f.overlay((5, 0xFF, v << 5)) for k, v in fans.items()},
            "vertical": {"FIXED": "", "SWING": f.overlay((1, 0x0F, 12))},
            "horizontal": {"FIXED": f.overlay((2, 0xFF, 0)), "SWING": f.overlay((2, 0xFF, 0xE0))},
            "health": {"OFF": f.overlay((3, 0xFF, 0)), "ON": f.overlay((3, 0xFF, 2))},
            "option": {
                "NONE": f.overlay((6, 0xFF, 0)),
                "QUIET": f.overlay((6, 0xFF, 0x80)),
                "TURBO": f.overlay((6, 0xFF, 0x40)),
            },
            "unit": {"A": f.overlay((0, 0xFF, 0xA6)), "B": f.overlay((0, 0xFF, 0x59))},
        },
        overrides=[{"when": {"power": "OFF"}, "code": f.overlay((1, 0x0F, 0), (4, 0xFF, 0), (7, 0xFF, 0))}],
        checksums=[{"type": "sum", "from": 0, "to": 12, "at": 13, "bitorder": "msb"}],
    )


# --- TCL112: 14 bytes, LSB first, sum of bytes 0-12, half degrees.
def tcl():
    f = Frame([("H-", 14, "-E")], lsb=True)
    modes = {"HEAT": 0x1, "DRY": 0x2, "COOL": 0x3, "FAN": 0x7, "AUTO": 0x8}
    fans = {"AUTO": 0x0, "QUIET": 0x1, "LOW": 0x2, "MEDIUM": 0x3, "HIGH": 0x5}
    template = [0x23, 0xCB, 0x26, 1, 0, 0x24, 0x3, 31 - 24, 0x40, 0, 0, 0, 0, 0]
    return remote(
        "TCL air conditioners with the TCL112 protocol (112 bits), with half degrees. Written from " + SOURCE + ".",
        38000,
        {
            "H": {"mark": 3100, "space": 1650},
            "0": {"mark": 500, "space": 350},
            "1": {"mark": 500, "space": 1100},
            "E": {"mark": 500, "space": 0},
        },
        f.template(template),
        {
            "power": {"ON": "", "OFF": ""},
            "mode": {k: f.overlay((6, 0xFF, v)) for k, v in modes.items()},
            "temperature": {
                name(t): f.overlay((7, 0xFF, 31 - int(t)), (12, 0xFF, 0x20 if t % 1 else 0))
                for t in degrees(16, 31, 0.5)
            },
            "fan": {k: f.overlay((8, 0x07, v)) for k, v in fans.items()},
            "vertical": {"FIXED": f.overlay((8, 0x38, 0)), "SWING": f.overlay((8, 0x38, 0x38))},
        },
        overrides=[{"when": {"power": "OFF"}, "code": f.overlay((5, 0xFF, 0x20), (6, 0xFF, 3))}],
        checksums=[{"type": "sum", "from": 0, "to": 12, "at": 13}],
    )


# --- Whirlpool DG11J1: 21 bytes in three parts, LSB first, two XOR checksums.
def whirlpool(model, low):
    f = Frame([("H-", 6, "-W-"), ("", 8, "-W-"), ("", 7, "-E")], lsb=True)
    modes = {"HEAT": 0x0, "AUTO": 0x1, "COOL": 0x2, "DRY": 0x3, "FAN": 0x4}
    fans = {"AUTO": 0x0, "LOW": 0x3, "MEDIUM": 0x2, "HIGH": 0x1}
    template = [0] * 21
    template[:4] = [0x83, 0x06, 0, (24 - low) << 4 | 0x2]
    template[6], template[15], template[18] = 128, 6, 8
    return remote(
        f"Whirlpool air conditioners with remote {model} ({low}-{low + 14} degrees). Written from {SOURCE}. "
        "The remote's power and swing buttons toggle: power=TOGGLE and swing=TOGGLE press them along with the "
        "settings, power=OFF sends the remote's off code; without them (KEEP) a code changes the settings "
        "of a running unit.",
        38000,
        {
            "H": {"mark": 9000, "space": 4494},
            "0": {"mark": 572, "space": 553},
            "1": {"mark": 572, "space": 1659},
            "W": {"mark": 572, "space": 7960},
            "E": {"mark": 572, "space": 0},
        },
        f.template(template),
        {
            "power": {"KEEP": "", "TOGGLE": f.overlay((2, 0x04, 4)), "OFF": f.overlay((2, 0x04, 4))},
            "mode": {k: f.overlay((3, 0x0F, v), (15, 0xFF, 23 if k == "AUTO" else 6)) for k, v in modes.items()},
            "temperature": {str(t): f.overlay((3, 0xF0, (t - low) << 4)) for t in degrees(low, low + 14)},
            "fan": {k: f.overlay((2, 0x03, v)) for k, v in fans.items()},
            "swing": {"KEEP": "", "TOGGLE": f.overlay((2, 0x80, 0x80), (8, 0xFF, 64))},
        },
        overrides=[{"when": {"power": "OFF"}, "code": f.overlay((3, 0x0F, 0), (15, 0xFF, 1))}],
        checksums=[{"type": "xor", "from": 2, "to": 12, "at": 13}, {"type": "xor", "from": 14, "to": 19, "at": 20}],
    )


REMOTES = {
    "lg/hvac_lg.json": lg(),
    "haier/hvac_haier_tundra.json": haier(),
    "tcl/hvac_tcl112.json": tcl(),
    "whirlpool/hvac_whirlpool_dg11j1_3a.json": whirlpool("DG11J1-3A", 18),
    "whirlpool/hvac_whirlpool_dg11j1_91.json": whirlpool("DG11J1-91", 16),
}


# --- The library's commands for the same feature values

# irlingo names the fan mode FAN, as its other air conditioner remotes do
E = {"FAN": "FAN_ONLY"}


def library_lg(f):
    if f["power"] == "OFF":
        return L.LgAcCommand(mode=L.LgAcMode.OFF)
    return L.LgAcCommand(
        mode=L.LgAcMode[E.get(f["mode"], f["mode"])], temperature=int(f["temperature"]), fan=L.LgAcFanSpeed[f["fan"]]
    )


def library_haier(f):
    return H.HaierTundraCommand(
        mode=H.HaierTundraMode[E.get(f["mode"], f["mode"])],
        temperature=int(f["temperature"]),
        power=f["power"] == "ON",
        fan=H.HaierTundraFanSpeed[f["fan"]],
        swing_v=f["vertical"] == "SWING",
        swing_h=f["horizontal"] == "SWING",
        unit=H.HaierUnit[f["unit"]],
        health=f["health"] == "ON",
        quiet=f["option"] == "QUIET",
        turbo=f["option"] == "TURBO",
    )


def library_tcl(f):
    return T.Tcl112Command(
        mode=T.Tcl112Mode[E.get(f["mode"], f["mode"])],
        temperature=float(f["temperature"]),
        power=f["power"] == "ON",
        fan=T.Tcl112FanSpeed[f["fan"]],
        swing_v=f["vertical"] == "SWING",
    )


def library_whirlpool(cls):
    def build(f):
        return cls(
            mode=W.WhirlpoolMode[E.get(f["mode"], f["mode"])],
            temperature=int(f["temperature"]),
            power_toggle=f["power"] != "KEEP",
            off_command=f["power"] == "OFF",
            fan=W.WhirlpoolFanSpeed[f["fan"]],
            swing_toggle=f["swing"] == "TOGGLE",
        )

    return build


LIBRARY = {
    "lg/hvac_lg.json": library_lg,
    "haier/hvac_haier_tundra.json": library_haier,
    "tcl/hvac_tcl112.json": library_tcl,
    "whirlpool/hvac_whirlpool_dg11j1_3a.json": library_whirlpool(W.WhirlpoolCommand),
    "whirlpool/hvac_whirlpool_dg11j1_91.json": library_whirlpool(W.WhirlpoolDg11j191Command),
}


DEFAULTS = {
    "lg/hvac_lg.json": {"power": "ON", "mode": "COOL", "temperature": "22", "fan": "AUTO"},
    "haier/hvac_haier_tundra.json": {
        "power": "ON",
        "mode": "COOL",
        "temperature": "22",
        "fan": "AUTO",
        "vertical": "FIXED",
        "horizontal": "FIXED",
        "health": "OFF",
        "option": "NONE",
        "unit": "A",
    },
    "tcl/hvac_tcl112.json": {"power": "ON", "mode": "COOL", "temperature": "24", "fan": "AUTO", "vertical": "FIXED"},
    "whirlpool/hvac_whirlpool_dg11j1_3a.json": {
        "power": "KEEP",
        "mode": "COOL",
        "temperature": "24",
        "fan": "AUTO",
        "swing": "KEEP",
    },
    "whirlpool/hvac_whirlpool_dg11j1_91.json": {
        "power": "KEEP",
        "mode": "COOL",
        "temperature": "24",
        "fan": "AUTO",
        "swing": "KEEP",
    },
}


def lg_frame(code):
    return int("".join(c for c in code if c in "01")[:28], 2)


def library_timings(path, features):
    """The library's timings, without a gap after the last mark: it sends nothing."""
    timings = LIBRARY[path](features).get_raw_timings()
    return timings[:-1] if timings[-1] < 0 else timings


def add_tests(path, data, remote):
    """The test vectors, each checked against the library."""
    default = DEFAULTS[path]
    tests = []

    def add(description, features):
        code = remote.encode(features)
        assert remote.timings(code) == library_timings(path, features), (path, features)
        tests.append({"description": description, "features": features, "outcome": code})
        return code

    if path.startswith("lg/"):
        # infrared-protocols tests/commands/test_lg_ac.py: frames captured from an LG remote
        for frame, features in [
            (0x8800B2D, {"power": "ON", "mode": "COOL", "temperature": "26", "fan": "MEDIUM"}),
            (0x8800992, {"power": "ON", "mode": "COOL", "temperature": "24", "fan": "MEDIUM_LOW"}),
            (0x88009A3, {"power": "ON", "mode": "COOL", "temperature": "24", "fan": "MEDIUM_HIGH"}),
            (0x88C0051, {"power": "OFF"}),
        ]:
            full = {**default, **features}
            code = add(f"Capture 0x{frame:07X}", full)
            assert lg_frame(code) == frame, (frame, code)
    if path.startswith("tcl/"):
        # infrared-protocols tests/commands/test_tcl112.py: a packet recorded from a TCL remote
        code = add(
            "Capture 23cb260100240307410000000084", {**default, "mode": "COOL", "temperature": "24", "fan": "QUIET"}
        )
        bits = "".join(c for c in code if c in "01")
        packet = bytes(int(bits[i : i + 8][::-1], 2) for i in range(0, 112, 8))
        assert packet == bytes.fromhex("23cb260100240307410000000084"), packet.hex()

    add("Default setting", default)
    for name, values in data["features"].items():
        for value in values:
            if value == default[name]:
                continue
            features = {**default, name: value}
            # QUIET and TURBO need COOL or HEAT, which the default has
            add(f"{name} {value}", features)
    if path.startswith("haier/"):
        add("Heating with the vertical louvre fixed", {**default, "mode": "HEAT"})
        add("Heating with the vertical louvre swinging", {**default, "mode": "HEAT", "vertical": "SWING"})
        add("Off while swinging", {**default, "power": "OFF", "vertical": "SWING", "horizontal": "SWING"})
    if path.startswith("lg/"):
        add("Dry always sends 24 degrees", {**default, "mode": "DRY", "temperature": "18"})
        add("Fan sends no temperature", {**default, "mode": "FAN", "temperature": "30", "fan": "HIGH"})
    if path.startswith("tcl/"):
        add("Off in heating", {**default, "power": "OFF", "mode": "HEAT", "temperature": "21.5"})
    if path.startswith("whirlpool/"):
        add("Switching on in auto mode", {**default, "power": "TOGGLE", "mode": "AUTO"})
        add("Off from auto mode", {**default, "power": "OFF", "mode": "AUTO"})
        add("Off and swing", {**default, "power": "OFF", "swing": "TOGGLE"})

    return tests


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--combinations", help="write every combination's features and code here")
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("encoder", os.path.join(REPO, "custom_components/irlingo/encoder.py"))
    encoder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(encoder)

    ok = True
    for path, data in REMOTES.items():
        remote = encoder.Remote(data, path)
        names = list(data["features"])
        same, differ, refused, lines = 0, [], 0, []
        for values in itertools.product(*(data["features"][n] for n in names)):
            features = dict(zip(names, values, strict=True))
            code = remote.encode(features)
            lines.append(json.dumps({"features": features, "outcome": code}))
            try:
                expected = library_timings(path, features)
            except ValueError:  # e.g. Haier QUIET outside COOL and HEAT
                refused += 1
                continue
            if remote.timings(code) == expected:
                same += 1
            else:
                differ.append(features)
        print(f"{path}: {same} identical, {len(differ)} different, {refused} the library refuses")
        for features in differ[:3]:
            print("   ", features)
        if differ:
            ok = False
            continue
        data["tests"] = add_tests(path, data, remote)
        file = os.path.join(REPO, "conf/remotes", path)
        os.makedirs(os.path.dirname(file), exist_ok=True)
        with open(file, "w") as out:
            json.dump(data, out, indent=2)
            out.write("\n")
        if args.combinations:
            os.makedirs(args.combinations, exist_ok=True)
            with open(os.path.join(args.combinations, path.replace("/", "_") + "l"), "w") as out:
                out.write("\n".join(lines) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
