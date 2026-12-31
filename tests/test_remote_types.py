"""The types of the remotes in conf/remotes: Home Assistant offers a remote
only under its types, and the website files it by them. Every remote has types
Home Assistant knows, every air conditioner remote is a climate one, and the
website builds from all of them. Only Python's standard library is needed."""

import ast
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
REMOTES = ROOT / "conf" / "remotes"


def device_types():
    """DEVICE_TYPES of the Home Assistant integration, read without importing it."""
    tree = ast.parse((ROOT / "custom_components" / "irlingo" / "const.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", None) == "DEVICE_TYPES":
            return ast.literal_eval(node.value)
    raise AssertionError("DEVICE_TYPES not found")


def remotes():
    for path in sorted(REMOTES.glob("*/*.json")):
        yield f"{path.parent.name}/{path.stem}", json.loads(path.read_text(encoding="utf-8"))


class RemoteTypesTest(unittest.TestCase):
    def test_every_remote_has_known_types(self):
        known = set(device_types())
        missing = [name for name, data in remotes() if not data.get("types")]
        self.assertEqual(missing, [], "remotes without types")
        unknown = {name: data["types"] for name, data in remotes() if not set(data.get("types", [])) <= known}
        self.assertEqual(unknown, {}, "types Home Assistant does not know")

    def test_air_conditioners_are_climate(self):
        not_climate = []
        for name, data in remotes():
            features = data.get("features", {})
            air_conditioner = name.split("/")[1].startswith("hvac_") or (
                "mode" in features and "temperature" in features and "key" not in features
            )
            if air_conditioner and "climate" not in data.get("types", []):
                not_climate.append(name)
        self.assertEqual(not_climate, [], "air conditioner remotes without the climate type")

    def test_website_builds(self):
        spec = importlib.util.spec_from_file_location("build_site", ROOT / "tools" / "build_site.py")
        build_site = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build_site)
        with tempfile.TemporaryDirectory() as out:
            site = Path(out) / "site"
            count = build_site.build(REMOTES, site, "0.0.0")
            build_site.install_page(site, "0.0.0", None)
            build_site.cli_page(site, "0.0.0", REMOTES)
            build_site.record_page(site)
            build_site.smartir_page(site)
            pages = {name: (site / name).read_text() for name in ("install.html", "cli.html", "record.html")}
            smartir = (site / "smartir.html").read_text()
            codes = (site / "smartir-codes.html").read_text()
            home = (site / "index.html").read_text()
            badge = json.loads((site / "badge.json").read_text())
        self.assertEqual(count, len(list(remotes())))
        for name, text in pages.items():
            self.assertIn("</main>", text, name)
        # smartir.html is doc/smartir.md: no Markdown left, the guide's links on GitHub
        self.assertIn("<h1>irlingo compared with SmartIR</h1>", smartir)
        self.assertIn("<table>", smartir)
        self.assertIn('href="https://github.com/mortenmathiasen/irlingo/blob/master/doc/home-assistant.md"', smartir)
        self.assertNotRegex(smartir, r"\*\*|\]\(|`")
        self.assertIn('href="smartir.html"', home)
        # The README's badge: the count of remotes
        self.assertEqual(("remotes", str(len(list(REMOTES.glob("*/*.json"))))), (badge["label"], badge["message"]))
        # smartir-codes.html links each remote to its page
        self.assertIn('<a href="m/panasonic/hvac_panasonic.html"><code>panasonic/hvac_panasonic</code></a>', codes)
        self.assertNotRegex(codes, r"\]\(|`|<b>|<i>")
        self.assertNotIn("m/tools/", codes)

    def test_markdown(self):
        spec = importlib.util.spec_from_file_location("build_site", ROOT / "tools" / "build_site.py")
        build_site = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build_site)
        self.assertEqual(
            '<code>a*b*</code> <b>bold</b> <i>it</i> <a href="https://x.org">x</a> &lt;',
            build_site.inline("`a*b*` **bold** *it* [x](https://x.org) <"),
        )
        html = build_site.markdown("# T\n\none\ntwo\n| a | b |\n|---|---|\n| 1 | 2 |\nafter\n\n## S")
        self.assertEqual(
            "<h1>T</h1>\n<p>one two</p>\n<table><tr><th>a</th><th>b</th></tr><tr><td>1</td><td>2</td></tr></table>"
            "\n<p>after</p>\n<h2>S</h2>",
            html,
        )


if __name__ == "__main__":
    unittest.main()
