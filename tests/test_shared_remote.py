"""tools/shared_remote.py: a shared recording's issue to a remote."""

import json
import os
import random
import shutil
import tempfile
import unittest
from pathlib import Path

import shared_remote

from test_identify import encoder, record, received

# The remotes converted from SmartIR that keep many codes whole take long and
# test nothing more
shared_remote.KEPT_WHOLE = False

HERE = Path(__file__).resolve().parent
CANDLES = HERE.parent / "conf" / "remotes" / "generic" / "led_candles_4.json"
CALENDAR = HERE.parent / "conf" / "remotes" / "generic" / "led_calendar_candle.json"


def issue(captures, remote="_No response_", device="LED candles"):
    return ("### Device\n\n%s\n\n### Remote control\n\n%s\n\n### Buttons\n\nON: on\n\n"
            "### Capture file\n\n```json\n%s```\n\n### Photo of the remote\n\n_No response_\n"
            % (device, remote, captures))


def candles(header="my_brand LED_candles, recorded in Home Assistant, with irlingo's Home Assistant integration"):
    remote = encoder.Remote(json.loads(CANDLES.read_text()), "generic/led_candles_4")
    rng = random.Random(3)
    codes = [(key, record.received_code(received(remote.timings(remote.encode({"key": key})), rng)))
             for key in ("ON", "OFF", "TIMER")]
    return record.captures_text(codes, header)


ODD = record.captures_text(
    [("A", [3333, 1111] + [777, 2222] * 10 + [777]), ("B", [3333, 1111] + [777, 555] * 10 + [777])],
    "acme Box_5, recorded in Home Assistant, with irlingo's Home Assistant integration")


class SharedRemoteTest(unittest.TestCase):
    def setUp(self):
        # the remotes and recordings are written below a copy of the layout
        self.dir = tempfile.mkdtemp()
        self.root = Path(self.dir)
        (self.root / "conf" / "remotes" / "generic").mkdir(parents=True)
        shutil.copy(CANDLES, self.root / "conf" / "remotes" / "generic")
        shutil.copy(CALENDAR, self.root / "conf" / "remotes" / "generic")
        (self.root / "tests" / "ircapture").mkdir(parents=True)
        self.saved_root, shared_remote.ROOT = shared_remote.ROOT, self.root

    def tearDown(self):
        shared_remote.ROOT = self.saved_root
        shutil.rmtree(self.dir)

    def test_fields(self):
        fields = shared_remote.issue_fields(issue('{"a": 1}\n'))
        self.assertEqual(fields["Device"], "LED candles")
        self.assertEqual(fields["Remote control"], "")
        self.assertEqual(fields["Capture file"], '{"a": 1}')

    def test_already_in_irlingo(self):
        summary, name = shared_remote.run(issue(candles()))
        self.assertIsNone(name)
        self.assertIn("generic/led_candles_4", summary)
        self.assertIn("ON → ON", summary)

    def test_added(self):
        summary, name = shared_remote.run(issue(ODD), "7")
        self.assertEqual(name, "acme/Box_5")
        remote = json.loads((self.root / "conf" / "remotes" / "acme" / "Box_5.json").read_text())
        self.assertEqual(remote["description"], "LED candles, recorded (issue #7)")
        self.assertEqual(list(remote["features"]["key"]), ["A", "B"])
        self.assertTrue((self.root / "tests" / "ircapture" / "Box_5.jsonl").is_file())
        # a second one of the same name gets another
        summary, name = shared_remote.run(issue(ODD), "8")
        self.assertEqual(name, "acme/Box_5_2")

    def test_name_from_manufacturer_and_device(self):
        body = ("### Manufacturer\n\nLG\n\n### Device\n\nNS77TY\n\n### Capture file\n\n```json\n%s```\n\n"
                "### Photo of the remote\n\n_No response_\n\n### Licence\n\n- [X] The recording\n" % ODD)
        summary, name = shared_remote.run(body, "9")
        self.assertEqual(name, "lg/NS77TY")  # the form wins over the capture file's header
        remote = json.loads((self.root / "conf" / "remotes" / "lg" / "NS77TY.json").read_text())
        self.assertEqual(remote["description"], "lg NS77TY, recorded (issue #9)")
        self.assertEqual(remote["types"], ["other"])

    def test_name_from_a_pi_recording(self):
        pi = ODD.replace("recorded in Home Assistant, with irlingo's Home Assistant integration",
                         "recorded on a Raspberry Pi, with irlingo --record", 1)
        summary, name = shared_remote.run(issue(pi), "10")
        self.assertEqual(name, "acme/Box_5")

    def test_types_from_the_header(self):
        typed = ODD.replace("Home Assistant integration", "Home Assistant integration; types: audio, tv", 1)
        summary, name = shared_remote.run(issue(typed))
        remote = json.loads((self.root / "conf" / "remotes" / "acme" / "Box_5.json").read_text())
        self.assertEqual(remote["types"], ["audio", "tv"])

    def test_types_from_the_form(self):
        body = issue(ODD).replace("### Buttons", "### Type\n\nAudio, TV, toaster\n\n### Buttons")
        summary, name = shared_remote.run(body)
        remote = json.loads((self.root / "conf" / "remotes" / "acme" / "Box_5.json").read_text())
        self.assertEqual(remote["types"], ["audio", "tv"])

    def test_compact_capture_file(self):
        # as Home Assistant's link carries it: without spaces
        compact = "\n".join(line if line.startswith("#") else json.dumps(json.loads(line), separators=(",", ":"))
                            for line in ODD.strip().splitlines()) + "\n"
        summary, name = shared_remote.run(issue(compact))
        self.assertEqual(name, "acme/Box_5")

    def test_compressed_capture_file(self):
        # as Home Assistant's link carries a long one: compressed
        import base64
        import zlib
        packed = base64.urlsafe_b64encode(zlib.compress(ODD.encode())).decode().rstrip("=")
        body = issue("# irlingo capture file, compressed (zlib, base64url): the GitHub Action unpacks it\n"
                     + "\n".join(packed[i:i + 76] for i in range(0, len(packed), 76)) + "\n")
        summary, name = shared_remote.run(body)
        self.assertEqual(name, "acme/Box_5")
        self.assertEqual((self.root / "tests" / "ircapture" / "Box_5.jsonl").read_text(), ODD.strip() + "\n")
        with self.assertRaisesRegex(shared_remote.SharedRemoteError, "cannot be unpacked"):
            shared_remote.run(issue("# irlingo capture file, compressed (zlib, base64url)\nnot-zlib\n"))

    def improvement(self, keys):
        """An issue improving generic/led_calendar_candle with these keys (name,
        remote file, key)."""
        rng = random.Random(5)
        codes = []
        for name, path, key in keys:
            remote = encoder.Remote(json.loads(path.read_text()), "x")
            codes.append((name, record.received_code(received(remote.timings(remote.encode({"key": key})), rng))))
        header = ("improves generic/led_calendar_candle, recorded in Home Assistant, with irlingo's Home "
                  "Assistant integration; carrier: 36700 Hz, 33 %")
        return issue(record.captures_text(codes, header)).replace("### Device", "### Manufacturer\n\ngeneric\n\n### Device")

    def test_improvement(self):
        target = self.root / "conf" / "remotes" / "generic" / "led_calendar_candle.json"
        summary, name = shared_remote.run(self.improvement([("ON", CALENDAR, "ON"), ("CANDLES", CANDLES, "ON")]), "12")
        self.assertEqual(name, "generic/led_calendar_candle")
        self.assertIn("improves **generic/led_calendar_candle**", summary)
        self.assertIn("Keys added: CANDLES.", summary)
        self.assertIn("Keys confirmed: ON.", summary)
        improved = json.loads(target.read_text())
        self.assertIn("CANDLES", improved["features"]["key"])
        self.assertEqual((improved["frequency"], improved["dutycycle"]), (36700, 0.33))
        self.assertEqual(improved["description"], json.loads(CALENDAR.read_text())["description"])
        recording = self.root / "tests" / "improvements" / "generic" / "led_calendar_candle-12.jsonl"
        self.assertTrue(recording.read_text().startswith("# improves generic/led_calendar_candle"))
        self.assertFalse((self.root / "conf" / "remotes" / "generic" / "LED_candles.json").exists())
        # the title of the pull request
        self.assertTrue(shared_remote.improved(self.improvement([("ON", CALENDAR, "ON")])))
        self.assertFalse(shared_remote.improved(issue(ODD)))

    def test_improvement_confirming_only(self):
        before = (self.root / "conf" / "remotes" / "generic" / "led_calendar_candle.json").read_text()
        body = self.improvement([("ON", CALENDAR, "ON")]).replace("; carrier: 36700 Hz, 33 %", "")
        summary, name = shared_remote.run(body, "13")
        self.assertIn("confirms keys of", summary)
        self.assertEqual(before, (self.root / "conf" / "remotes" / "generic" / "led_calendar_candle.json").read_text())
        self.assertTrue((self.root / "tests" / "improvements" / "generic" / "led_calendar_candle-13.jsonl").is_file())

    def test_improving_an_unknown_remote(self):
        body = self.improvement([("ON", CALENDAR, "ON")]).replace("improves generic/led_calendar_candle", "improves acme/none")
        with self.assertRaisesRegex(shared_remote.SharedRemoteError, "no remote acme/none"):
            shared_remote.run(body)

    def test_improvements_are_in_the_remotes(self):
        """Every shared improvement: its remote sends every key recorded."""
        improve = shared_remote.integration_module("improve")
        for path in sorted((HERE / "improvements").glob("*/*.jsonl")):
            with self.subTest(path.name):
                text = path.read_text()
                settings = record.is_settings(text)
                recording = record.parse_settings(text) if settings else record.parse_captures(text)
                name = improve.improved_remote(recording.header)
                remote = json.loads((HERE.parent / "conf" / "remotes" / ("%s.json" % name)).read_text())
                if settings:
                    result = improve.improve_settings(remote, name, recording)
                else:
                    result = improve.improve(remote, name, recording)
                self.assertEqual([], result.added + result.corrected + result.unmatched)

    def test_air_conditioner_improvement(self):
        """An improvement of an air conditioner's remote: a confirmed state,
        and a fan speed the remote lacks, added."""
        panasonic = HERE.parent / "conf" / "remotes" / "panasonic" / "hvac_panasonic.json"
        (self.root / "conf" / "remotes" / "panasonic").mkdir()
        shutil.copy(panasonic, self.root / "conf" / "remotes" / "panasonic")
        data = json.loads(panasonic.read_text())
        data.pop("tests")
        remote = encoder.Remote(data, "x")
        heat = {"mode": "HEAT", "temperature": "22", "fan": "AUTO"}
        # a TURBO sending VERYFAST's code
        turbo = remote.timings(remote.encode(dict(heat, fan="VERYFAST")))
        recording = record.SettingsRecording(
            "improves panasonic/hvac_panasonic, recorded in Home Assistant, with irlingo's Home Assistant integration")
        recording.put(heat, record.received_settings(remote.timings(remote.encode(heat))))
        recording.put(dict(heat, fan="TURBO"), record.received_settings(turbo))
        summary, name = shared_remote.run(issue(recording.text()), "21")
        self.assertEqual(name, "panasonic/hvac_panasonic")
        self.assertIn("Values added: fan TURBO.", summary)
        self.assertIn("Settings confirmed: HEAT, 22 °C, fan AUTO.", summary)
        improved = json.loads((self.root / "conf" / "remotes" / "panasonic" / "hvac_panasonic.json").read_text())
        self.assertIn("TURBO", improved["features"]["fan"])
        self.assertTrue((self.root / "tests" / "improvements" / "panasonic" / "hvac_panasonic-21.jsonl").is_file())

    def test_air_conditioner_irlingo_has(self):
        """A recorded air conditioner irlingo already has, in its own names."""
        (self.root / "conf" / "remotes" / "panasonic").mkdir()
        for model in ("hvac_panasonic", "hvac_panasonic_dke"):
            shutil.copy(HERE.parent / "conf" / "remotes" / "panasonic" / ("%s.json" % model),
                        self.root / "conf" / "remotes" / "panasonic")
        data = json.loads((HERE.parent / "conf" / "remotes" / "panasonic" / "hvac_panasonic_dke.json").read_text())
        data.pop("tests")
        dke = encoder.Remote(data, "x")
        recording = record.SettingsRecording("acme AC, recorded in Home Assistant, with irlingo's Home Assistant integration")
        for label, real in (({"mode": "HEAT", "temperature": "22", "fan": "AUTO"}, {"power": "ON", "mode": "HEAT", "temperature": "22", "fan": "AUTO"}),
                            ({"mode": "COOL", "temperature": "25", "fan": "LOW"}, {"power": "ON", "mode": "COOL", "temperature": "25", "fan": "2"})):
            recording.put(label, record.received_settings(dke.timings(dke.encode(real))))
        summary, name = shared_remote.run(issue(recording.text()))
        self.assertIsNone(name)
        self.assertIn("**panasonic/hvac_panasonic_dke**", summary)

    def test_name_from_the_remote_control(self):
        summary, name = shared_remote.run(issue(ODD.replace("acme Box_5, recorded in", "made in"), "Acme RC 12"))
        self.assertEqual(name, "acme/RC_12")

    def test_errors(self):
        for body, message in ((issue(""), "no capture file"), (issue("not json\n"), "cannot be read")):
            with self.assertRaisesRegex(shared_remote.SharedRemoteError, message):
                shared_remote.run(body)

    def test_main(self):
        path = os.path.join(self.dir, "issue.md")
        with open(path, "w") as f:
            f.write(issue("not json\n"))
        output = os.path.join(self.dir, "output")
        os.environ["GITHUB_OUTPUT"] = output
        try:
            self.assertEqual(0, shared_remote.main(["--body", path]))
        finally:
            del os.environ["GITHUB_OUTPUT"]
        with open(output) as f:
            self.assertEqual(f.read(), "name=\nadded=false\ntitle=Add the shared remote \n")


if __name__ == "__main__":
    unittest.main()
