#!/usr/bin/env python3
"""The Home Assistant integration's identify.py and record.py: finding the
remote of a received code, and making a remote from recorded codes.

Received codes are simulated from what the remotes send: every duration off by
up to 8 %, marks 60 µs longer and spaces 60 µs shorter, as IR receivers report
them. Only Python's standard library is needed.
"""

import importlib.util
import json
from pathlib import Path
import random
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parent.parent
INTEGRATION = ROOT / "custom_components" / "irlingo"
REMOTES = ROOT / "conf" / "remotes"


def integration_module(name):
    """A module of the integration that needs no Home Assistant."""
    package = "irlingo_integration"
    if package not in sys.modules:
        module = types.ModuleType(package)
        module.__path__ = [str(INTEGRATION)]
        sys.modules[package] = module
    spec = importlib.util.spec_from_file_location(f"{package}.{name}", INTEGRATION / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


encoder = integration_module("encoder")
identify = integration_module("identify")
record = integration_module("record")


def load(name):
    data = json.loads((REMOTES / f"{name}.json").read_text())
    data.pop("tests", None)
    return encoder.Remote(data, name)


def received(timings, rng):
    """What a receiver reports for these timings."""
    out = []
    for value in timings:
        factor = rng.uniform(0.92, 1.08)
        out.append(int(value * factor) + 60 if value > 0 else -max(50, int(-value * factor) - 60))
    return out


class FirstFrame(unittest.TestCase):
    def test_marks_and_spaces(self):
        self.assertEqual(
            identify.first_frame([-500, 9000, -4500, 560, -560, 560, -40000, 9000]), [9000, 4500, 560, 560, 560]
        )

    def test_repeated_marks_and_spaces_add_up(self):
        self.assertEqual(identify.first_frame([500, 400, -300, -200, 600]), [900, 500, 600])

    def test_a_lone_pulse_before_the_code_is_skipped(self):
        code = [560, -560] * 8 + [560]
        self.assertEqual(identify.first_frame([3000, -20000, *code]), [abs(v) for v in code])

    def test_frame_limit(self):
        code = [560, -560] * 7 + [560]
        both = [*code, -7000, *code]
        self.assertEqual(len(identify.first_frame(both, 6000)), 15)
        self.assertEqual(len(identify.first_frame(both, 10000)), 31)


class Fingerprints(unittest.TestCase):
    def test_too_short(self):
        self.assertIsNone(identify.fingerprint([560] * 11))
        self.assertIsNotNone(identify.fingerprint([560] * 12))

    def test_a_key_is_found_with_its_number(self):
        remote = load("sony/RM-ED011")
        matcher = identify.Matcher({"sony/RM-ED011": identify.remote_fingerprints(remote)})
        keys = list(remote.features["key"])
        rng = random.Random(1)
        for number, key in enumerate(keys):
            hits = matcher.match(received(remote.timings(remote.encode({"key": key})), rng))
            self.assertIn(("sony/RM-ED011", number), hits, key)

    def test_every_remote(self):
        """Nearly every remote with keys, and every air conditioner, is found
        from one received code."""
        index = identify.build_index(REMOTES)
        matcher = identify.Matcher(index)
        rng = random.Random(1)
        tried = {"keys": 0, "climate": 0}
        found = {"keys": 0, "climate": 0}
        for name in index:
            remote = load(name)
            if "key" in remote.features:
                kind, features = "keys", {"key": rng.choice(list(remote.features["key"]))}
            else:
                kind = "climate"
                features = {feature: rng.choice(list(values)) for feature, values in remote.features.items()}
            try:
                timings = remote.timings(remote.encode(features))
            except encoder.EncodeError:
                continue
            prints, _ = identify.code_fingerprints(timings)
            if kind == "keys" and not prints:
                continue  # too short to identify
            tried[kind] += 1
            if name in {hit[0] for hit in matcher.match(received(timings, rng))}:
                found[kind] += 1
        self.assertGreater(tried["keys"], 3000)
        self.assertGreaterEqual(found["keys"] / tried["keys"], 0.95, found)
        self.assertEqual(found["climate"], tried["climate"])


class Recording(unittest.TestCase):
    def test_a_recorded_remote_sends_and_is_found(self):
        remote = load("generic/led_candles_4")
        rng = random.Random(2)
        codes = []
        for key in remote.features["key"]:
            repeat = [-40000, 9000, -2250, 560]  # a NEC repeat code after the code
            codes.append(
                (key, record.received_code(received(remote.timings(remote.encode({"key": key})), rng) + repeat))
            )
        text = record.derive_remote(codes, "My candles", ["light"])
        data = json.loads(text)
        self.assertEqual(data["description"], "My candles")
        self.assertEqual(data["types"], ["light"])
        self.assertEqual(list(data["features"]["key"]), list(remote.features["key"]))
        made = encoder.Remote(data, "my/candles")
        matcher = identify.Matcher({"my/candles": identify.remote_fingerprints(made)})
        for number, key in enumerate(remote.features["key"]):
            hits = matcher.match(received(remote.timings(remote.encode({"key": key})), rng))
            self.assertEqual(hits, [("my/candles", number)], key)

    def test_a_repeat_code_alone_is_no_code(self):
        self.assertIsNone(record.received_code([9000, -2250, 560]))

    def test_captures_as_ircapture_writes_them(self):
        lines = record.captures_text([("ON", [9000, 4500, 560])], "Candles").splitlines()
        self.assertEqual(lines[0], "# Candles")
        self.assertEqual(
            json.loads(lines[1]), {"features": {"key": "ON"}, "durations": [9000, 4500, 560], "frequency": 38000}
        )

    def test_codes_making_no_remote(self):
        with self.assertRaises(record.RecordError):
            record.derive_remote([("A", [500] * 20), ("A", [900] * 21)], "Broken", ["other"])


if __name__ == "__main__":
    unittest.main()
