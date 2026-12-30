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
        from one received code; but remotes converted from SmartIR that keep
        more than 50 codes whole, whose many codes take long."""
        index = {}
        for path in sorted(REMOTES.glob("*/*.json")):
            source = json.loads(path.read_text(encoding="utf-8")).get("source")
            if isinstance(source, dict) and source.get("whole", 0) > 50:
                continue
            name = f"{path.parent.name}/{path.stem}"
            if (entry := identify._fingerprint_file(path, name)) is not None:
                index[name] = entry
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

    def test_sony_codes_keep_their_repeats(self):
        """A Sony remote repeats a key's code every 45 ms while it is held, and
        Sony devices want it more than once: three frames are kept, however
        long the key was held; a code repeated later keeps one."""
        remote = load("sony/RM-ED011")
        rng = random.Random(3)
        sent = remote.timings(remote.encode({"key": "KEY_MUTE"}))
        frame = record.received_code(sent[:25])
        self.assertEqual(len(frame), 25)
        held = sent + [-26000] + sent  # six frames
        code = record.received_code(received(held, rng))
        self.assertEqual(len(code), 77)
        self.assertEqual(record.split_repeats(code)[1], 3)
        self.assertTrue(record.same_code(code, [abs(t) for t in sent]))
        glitch = list(sent)
        glitch[27] = -850  # a space of the second frame received 40 % long
        self.assertEqual(len(record.received_code(glitch)), 77)
        twice = sent[:51]
        self.assertEqual(len(record.received_code(twice)), 77)
        later = sent[:25] + [-90000] + sent[:25] + [-90000] + sent[:25]
        self.assertEqual(len(record.received_code(later)), 25)
        self.assertEqual(record.split_repeats(frame), (frame, 1, 0))
        # a quick tap, once, is the same key
        self.assertTrue(record.same_key(frame, code))
        self.assertEqual(record.fuller(frame, code), code)
        self.assertEqual(record.fuller(code, frame), code)
        self.assertFalse(record.same_key(frame, record.received_code(remote.timings(remote.encode({"key": "KEY_1"})))))

    def test_a_recorded_sony_remote_sends_three_frames(self):
        """Every key of a recorded Sony remote is sent three times, its own
        bits in every frame; a NEC key recorded with them once."""
        sony, nec = load("sony/RM-ED011"), load("generic/led_candles_4")
        rng = random.Random(6)
        keys = ["KEY_POWER", "KEY_MUTE", "KEY_1", "KEY_VOLUMEUP"]
        codes = [(key, record.received_code(received(sony.timings(sony.encode({"key": key})), rng))) for key in keys]
        for remote in (sony, encoder.Remote(json.loads(record.derive_remote(codes, "My TV", ["tv"], 40000)), "my/tv")):
            for key, code in codes:
                sent = [abs(t) for t in remote.timings(remote.encode({"key": key}))]
                self.assertTrue(record.same_code(sent, code), key)
        # a key only tapped, received once, is sent like the others
        tapped = record.received_code(received(sony.timings(sony.encode({"key": "KEY_2"}))[:25], rng))
        made = encoder.Remote(json.loads(record.derive_remote([*codes, ("KEY_2", tapped)], "TV", ["tv"])), "my/tv")
        self.assertEqual(len(made.timings(made.encode({"key": "KEY_2"}))), 77)
        candle = list(nec.features["key"])[0]
        codes.append(("CANDLE", record.received_code(received(nec.timings(nec.encode({"key": candle})), rng))))
        made = encoder.Remote(json.loads(record.derive_remote(codes, "Mixed", ["other"])), "my/mixed")
        for key, code in codes:
            sent = [abs(t) for t in made.timings(made.encode({"key": key}))]
            self.assertTrue(record.same_code(sent, code), key)
        self.assertEqual(len(codes[-1][1]), len(made.timings(made.encode({"key": "CANDLE"}))))

    def test_a_repeat_code_alone_is_no_code(self):
        self.assertIsNone(record.received_code([9000, -2250, 560]))

    def test_captures_as_ircapture_writes_them(self):
        lines = record.captures_text([("ON", [9000, 4500, 560])], "Candles").splitlines()
        self.assertEqual(lines[0], "# Candles")
        self.assertEqual(
            json.loads(lines[1]), {"features": {"key": "ON"}, "durations": [9000, 4500, 560], "frequency": 38000}
        )

    def test_keys_of_any_shape_are_sent_as_recorded(self):
        """Keys ir2irlingo cannot explain by their features, a plain on/off
        pattern and random pulses, make a remote too, which sends each key's
        durations as recorded."""
        rng = random.Random(5)
        sony = [2400, 600, 1200, 600, 600, 600, 1200, 600, 600, 600, 600, 600, 1200]
        codes = [
            ("PATTERN", [500, 500] * 15 + [500]),
            ("RANDOM", [rng.randint(300, 3000) for _ in range(31)]),
            ("SONY", sony),
            ("OTHER", [rng.randint(300, 3000) for _ in range(25)]),
        ]
        self.assert_sent_as_recorded(codes[:1])  # one kind of mark/space pair only
        self.assert_sent_as_recorded(codes)

    def assert_sent_as_recorded(self, codes):
        made = encoder.Remote(json.loads(record.derive_remote(codes, "Odd keys", ["other"])), "my/odd")
        for key, durations in codes:
            sent = [abs(t) for t in made.timings(made.encode({"key": key}))]
            frame, count, gap = record.split_repeats(durations)
            sent_count = record.split_repeats(sent)[1]
            if count == 1 and sent_count > 1:
                # received once, like a repeated code of the recording: sent as often
                like = [record.split_repeats(d) for _, d in codes]
                self.assertTrue(any(c > 1 and len(f) == len(frame) for f, c, _ in like), key)
                count, gap = sent_count, record.split_repeats(sent)[2]
            durations = ([*frame, gap] * count)[:-1]  # a repeated code: its first frame each time
            self.assertEqual(len(sent), len(durations), key)
            for a, b in zip(sent, durations, strict=True):
                self.assertLessEqual(abs(a - b), 0.2 * max(a, b), key)

    def test_keys_of_many_remotes_in_one_recording(self):
        """Keys of different remotes, as a receiver reports them, recorded as
        one remote: each is sent as recorded, also those ir2irlingo cannot
        explain by its features."""
        rng = random.Random(1)  # two of these need ir2irlingo's fallback
        names = sorted(f"{p.parent.name}/{p.stem}" for p in REMOTES.glob("*/*.json"))
        for _ in range(40):
            codes = []
            while len(codes) < rng.randint(2, 6):
                remote = load(rng.choice(names))
                if "key" not in remote.features:
                    continue
                key = rng.choice(list(remote.features["key"]))
                durations = record.received_code(received(remote.timings(remote.encode({"key": key})), rng))
                if durations and len(durations) <= 400:
                    codes.append((f"K{len(codes)}", durations))
            self.assert_sent_as_recorded(codes)

    def test_a_remote_with_a_toggle_bit(self):
        """An RC5 remote: each key's code on the other presses, often of
        another length, is kept in the toggle section, and sent every other
        press."""
        remote = load("philips/28PT7207_Philips_28PT7207")
        rng = random.Random(4)
        keys = list(remote.features["key"])[:8]
        codes, toggles = [], {}
        for key in keys:
            codes.append((key, record.received_code(received(remote.timings(remote.encode({"key": key})), rng))))
            toggles[key] = record.received_code(received(remote.timings(remote.encode({"key": key}, True)), rng))
        self.assertTrue(any(len(toggles[key]) != len(code) for key, code in codes))
        data = json.loads(record.derive_remote(codes, "RC5", ["tv"], 36000, toggles))
        self.assertEqual(data["frequency"], 36000)
        self.assertEqual(list(data["toggle"]["key"]), keys)
        made = encoder.Remote(data, "my/rc5")
        for key, code in codes:
            for toggled, durations in ((False, code), (True, toggles[key])):
                sent = [abs(t) for t in made.timings(made.encode({"key": key}, toggled))]
                self.assertTrue(record.same_code(sent, durations), (key, toggled))

    def test_captures_read_back(self):
        """A capture file written by recording reads back the same, toggled
        codes and the carrier measured included."""
        codes = [("ON", [9000, 4500, 560, 560, 560]), ("OFF", [9000, 4500, 560, 1690, 560])]
        toggles = {"OFF": [9000, 4500, 1690, 560, 560]}
        text = record.captures_text(codes, "My candles", 36000, toggles, (36085, 0.33))
        recording = record.parse_captures(text)
        self.assertEqual(recording.header, "My candles")
        self.assertEqual(recording.codes, codes)
        self.assertEqual(recording.toggles, toggles)
        self.assertEqual((recording.frequency, recording.measured), (36000, (36085, 0.33)))
        self.assertEqual(recording.text(), text)
        with self.assertRaisesRegex(record.RecordError, "not of keys"):
            record.parse_captures('{"features": {"mode": "HEAT"}, "durations": [1, 2]}\n')

    def test_same_code(self):
        code = [9000, 4500, 560, 560, 560, 1690, 560]
        self.assertTrue(record.same_code(code, [9300, 4300, 620, 500, 620, 1600, 610]))
        self.assertFalse(record.same_code(code, code[:-2]))
        self.assertFalse(record.same_code(code, [9000, 4500, 560, 1690, 560, 1690, 560]))

    def test_codes_making_no_remote(self):
        with self.assertRaises(record.RecordError):
            record.derive_remote([("A", [500] * 20), ("A", [900] * 21)], "Broken", ["other"])


if __name__ == "__main__":
    unittest.main()
