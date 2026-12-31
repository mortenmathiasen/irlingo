"""doc/esphome-codes.md, the irlingo remote of each of ESPHome's IR climate
platforms and heatpumpir protocols (tools/esphome_codes.py)."""

import contextlib
import io
from pathlib import Path
import re
import tempfile
import unittest

import esphome_codes as codes

HERE = Path(__file__).resolve().parent
CAPTURE = HERE.parent / "tools" / "esphome_climate_ir" / "capture.cpp"


class EsphomeCodesTest(unittest.TestCase):
    def setUp(self):
        self.described = codes.descriptions()

    def test_page_is_up_to_date(self):
        self.assertEqual(0, codes.main(["--check"]), "run tools/esphome_codes.py")

    def test_every_platform_the_recorder_knows(self):
        recorded = set(re.findall(r'^\s+\{"([a-z0-9_]+)",\s*make', CAPTURE.read_text(), re.M))
        self.assertEqual(recorded, {capture for _, _, capture in codes.PLATFORMS})

    def test_remotes_name_their_platform(self):
        """Each remote of the page exists and its description names the
        platform or protocol; no remote names one the page lacks."""
        for capture, remote in codes.platform_remotes(self.described).items():
            if remote:
                self.assertIn(remote, self.described, capture)
                platform = next(p for p, _, c in codes.PLATFORMS if c == capture)
                self.assertIn(platform, self.described[remote], capture)
        for protocol, remote in codes.protocol_remotes(self.described).items():
            if remote:
                self.assertIn("arduino-heatpumpir", self.described[remote], protocol)
        known = {c for _, _, c in codes.PLATFORMS}
        for remote, description in self.described.items():
            for capture in re.findall(r"as the (\S+) platform of ESPHome", description):
                self.assertIn(capture, known, remote)

    def test_page(self):
        page = codes.markdown(self.described)
        self.assertIn("| `gree` | `yan` | `gree/hvac_gree_yan_esphome` |", page)
        self.assertIn("| `fujitsu_general` | `ARRAH2E` | `fujitsu/hvac_fujitsu_awyz` |", page)
        self.assertIn("| `airton` |  | none yet |", page)
        self.assertIn("| `greeyan` | `gree/hvac_gree_yan` |", page)
        self.assertIn("| `greeya` | `gree/hvac_gree_yaa` |", page)
        self.assertIn("| `mitsubishi_heavy_kj` | `mitsubishi/hvac_mitsubishi_kj` |", page)
        self.assertIn("| `nibe` | `nibe/hvac_nibe` |", page)
        self.assertIn("| `carrier_nqv` | `carrier/hvac_carrier_nqv` |", page)
        self.assertIn("```yaml", page)
        # Every protocol, none twice
        self.assertEqual(len(codes.PROTOCOLS), len(set(codes.PROTOCOLS)))
        # Most have a remote
        found = codes.platform_remotes(self.described)
        self.assertGreater(sum(1 for r in found.values() if r), 30)

    def test_main(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "page.md"
            quiet = io.StringIO()
            with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
                self.assertEqual(1, codes.main(["-o", str(out), "--check"]))
                self.assertEqual(0, codes.main(["-o", str(out)]))
                self.assertEqual(0, codes.main(["-o", str(out), "--check"]))
                out.write_text("changed")
                self.assertEqual(1, codes.main(["-o", str(out), "--check"]))
            self.assertIn("not up to date", quiet.getvalue())


if __name__ == "__main__":
    unittest.main()
