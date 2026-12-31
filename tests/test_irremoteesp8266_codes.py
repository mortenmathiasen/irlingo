"""doc/irremoteesp8266-codes.md, the irlingo remote of each of
IRremoteESP8266's air conditioner protocols (tools/irremoteesp8266_codes.py)."""

import contextlib
import io
from pathlib import Path
import re
import tempfile
import unittest

import irremoteesp8266_codes as codes

PATTERN = r"the (\w+) protocol(?: \(model (\w+)\))?, as IRremoteESP8266"


class Irremoteesp8266CodesTest(unittest.TestCase):
    def setUp(self):
        self.described = codes.descriptions()

    def test_page_is_up_to_date(self):
        self.assertEqual(0, codes.main(["--check"]), "run tools/irremoteesp8266_codes.py")

    def test_protocols(self):
        """Each recorder name once, made of the protocol and model."""
        names = [capture for _, _, capture in codes.PROTOCOLS]
        self.assertEqual(len(names), len(set(names)))
        for protocol, model, capture in codes.PROTOCOLS:
            expected = protocol.lower() + (f"_{model.lower()}" if model else "")
            self.assertEqual(expected, capture)
        for capture in list(codes.ALSO) + list(codes.WHY):
            self.assertIn(capture, names)

    def test_remotes_name_their_protocol(self):
        """Each remote of the page exists; one of its own names the protocol
        and model, one it shares names none; no remote names a protocol the
        page lacks."""
        known = {(p, m) for p, m, _ in codes.PROTOCOLS}
        for capture, (remote, own) in codes.protocol_remotes(self.described).items():
            if remote:
                self.assertIn(remote, self.described, capture)
                if not own:
                    self.assertNotIn(capture, codes.WHY)
        for remote, description in self.described.items():
            for protocol, model in re.findall(PATTERN, description):
                self.assertIn((protocol, model or None), known, remote)
        for capture, remote in codes.ALSO.items():
            self.assertIn(remote, self.described, capture)

    def test_page(self):
        page = codes.markdown(self.described)
        self.assertIn("| `YORK` |  | none yet |", page)
        self.assertIn("| `FUJITSU_AC` | `ARRAH2E` |", page)
        self.assertIn("Tasmota", page)
        found = codes.protocol_remotes(self.described)
        self.assertGreater(sum(1 for r, _ in found.values() if r), 60)

    def test_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "page.md"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(0, codes.main(["-o", str(out)]))
            self.assertEqual(codes.markdown(self.described), out.read_text(encoding="utf-8"))
            out.write_text("old", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(1, codes.main(["-o", str(out), "--check"]))


if __name__ == "__main__":
    unittest.main()
