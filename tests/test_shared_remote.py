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

CANDLES = Path(__file__).resolve().parent.parent / "conf" / "remotes" / "generic" / "led_candles_4.json"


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
            self.assertEqual(f.read(), "name=\nadded=false\n")


if __name__ == "__main__":
    unittest.main()
