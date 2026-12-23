#!/usr/bin/env python3
"""Build irlingo's website from conf/remotes: a searchable list of the remotes,
a page per manufacturer and a page per remote, with its keys or settings and
how to send it from Home Assistant, ESPHome and the irlingo command.

    tools/build_site.py --version 3.10.0 -o _site

The GitHub Pages workflow builds it for each release, so the pages show the
remotes that release has.
"""

import argparse
import html
import json
from pathlib import Path
import shutil
import sys
from urllib.parse import quote

REPO = "https://github.com/mortenmathiasen/irlingo"
SITE = "https://mortenmathiasen.github.io/irlingo"
HACS_URL = (
    "https://my.home-assistant.io/redirect/hacs_repository/"
    "?owner=mortenmathiasen&amp;repository=irlingo&amp;category=integration"
)
ADD_URL = "https://my.home-assistant.io/redirect/config_flow_start/?domain=irlingo"
ROOT = Path(__file__).resolve().parents[1]

TYPE_NAMES = {
    "climate": "Air conditioner",
    "tv": "TV",
    "settopbox": "Set-top box",
    "player": "Player",
    "audio": "Audio",
    "projector": "Projector",
    "computer": "PC",
    "fan": "Fan",
    "light": "Light",
    "other": "Other",
}

CSS = """
:root { --bg: #fff; --fg: #1d1d1f; --muted: #5f6368; --line: #e3e3e3;
  --card: #f7f7f8; --accent: #0b63ce; }
@media (prefers-color-scheme: dark) {
  :root { --bg: #111; --fg: #e8e8e8; --muted: #a0a0a0; --line: #2c2c2c;
    --card: #1b1b1b; --accent: #6aa7ff; } }
* { box-sizing: border-box; }
body { margin: 0; font: 16px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif;
  background: var(--bg); color: var(--fg); }
main, header, footer { max-width: 920px; margin: 0 auto; padding: 0 20px; }
header { padding-top: 18px; display: flex; gap: 18px; align-items: baseline;
  flex-wrap: wrap; }
header .brand { font-weight: 700; font-size: 20px; color: var(--fg);
  text-decoration: none; }
header nav a { margin-right: 14px; }
footer { color: var(--muted); font-size: 14px; padding-top: 30px;
  padding-bottom: 40px; border-top: 1px solid var(--line); margin-top: 40px; }
a { color: var(--accent); }
h1 { font-size: 30px; line-height: 1.2; margin: 26px 0 8px; }
h2 { font-size: 21px; margin: 30px 0 10px; }
.lead { font-size: 18px; color: var(--muted); margin-top: 0; }
.muted { color: var(--muted); }
.ways { display: grid; grid-template-columns: repeat(auto-fit, minmax(max(240px, 40%), 1fr));
  gap: 12px; margin: 18px 0; }
.ways div, .box { background: var(--card); border: 1px solid var(--line);
  border-radius: 10px; padding: 14px 16px; }
.ways b { display: block; margin-bottom: 4px; }
input[type=search] { width: 100%; font: inherit; padding: 11px 14px;
  border-radius: 10px; border: 1px solid var(--line); background: var(--card);
  color: var(--fg); }
.chips { margin: 10px 0 4px; display: flex; flex-wrap: wrap; gap: 6px; }
.chip { font: inherit; font-size: 14px; border: 1px solid var(--line);
  background: var(--card); color: var(--fg); border-radius: 999px;
  padding: 3px 12px; cursor: pointer; }
.chip[aria-pressed=true] { background: var(--accent); color: #fff;
  border-color: var(--accent); }
.tag { display: inline-block; font-size: 12px; border: 1px solid var(--line);
  border-radius: 999px; padding: 0 8px; margin-left: 6px; color: var(--muted);
  white-space: nowrap; }
ul.list { list-style: none; padding: 0; margin: 0; }
ul.list li { padding: 7px 0; border-bottom: 1px solid var(--line); }
ul.cols { columns: 4 160px; padding: 0; list-style: none; margin: 0; }
ul.cols li { padding: 2px 0; break-inside: avoid; }
code, pre { font: 14px/1.45 ui-monospace, SFMono-Regular, Menlo, monospace; }
pre { background: var(--card); border: 1px solid var(--line); border-radius: 10px;
  padding: 12px 14px; overflow-x: auto; }
.keys code { display: inline-block; background: var(--card);
  border: 1px solid var(--line); border-radius: 6px; padding: 1px 7px;
  margin: 3px 3px 0 0; }
table { border-collapse: collapse; width: 100%; }
td, th { text-align: left; border-bottom: 1px solid var(--line); padding: 6px 8px;
  vertical-align: top; }
img.photo { max-width: 100%; max-height: 420px; border-radius: 10px; }
"""

SEARCH_JS = """
const box = document.getElementById('q'), out = document.getElementById('results');
const chips = [...document.querySelectorAll('.chip')];
let remotes = [], type = '';
fetch('remotes.json').then(r => r.json()).then(d => { remotes = d; show(); });
chips.forEach(c => c.addEventListener('click', () => {
  type = type === c.dataset.type ? '' : c.dataset.type;
  chips.forEach(x => x.setAttribute('aria-pressed', x.dataset.type === type));
  show();
}));
box.addEventListener('input', show);
const norm = s => s.toLowerCase().replace(/[^a-z0-9]+/g, '');
function show() {
  const words = box.value.toLowerCase().split(/\\s+/).filter(Boolean).map(norm);
  if (!words.length && !type) { out.innerHTML = ''; return; }
  const hits = remotes.filter(r => (!type || r.t.includes(type)) &&
    words.every(w => norm(r.m + ' ' + r.n + ' ' + r.d).includes(w)));
  out.innerHTML = '<p class="muted">' + hits.length + ' remote' +
    (hits.length === 1 ? '' : 's') + (hits.length > 200 ? ', the first 200:' : '') + '</p>' +
    '<ul class="list">' + hits.slice(0, 200).map(r =>
      '<li><a href="' + r.u + '">' + esc(r.m + '/' + r.n) + '</a>' +
      r.t.map(t => '<span class="tag">' + esc(TYPES[t] || t) + '</span>').join('') +
      '<br><span class="muted">' + esc(r.d) + '</span></li>').join('') + '</ul>';
}
function esc(s) { return s.replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'})[c]); }
"""


def e(text: str) -> str:
    return html.escape(str(text), quote=True)


def page(title: str, description: str, body: str, depth: int, path: str) -> str:
    up = "../" * depth
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{SITE}/{path}">
<link rel="stylesheet" href="{up}style.css">
</head>
<body>
<header><a class="brand" href="{up}index.html">irlingo</a>
<nav><a href="{up}index.html#search">Find a remote</a><a href="{up}manufacturers.html">Manufacturers</a>\
<a href="{up}install.html">Install</a><a href="{up}api/">API</a><a href="{REPO}">GitHub</a></nav></header>
<main>
{body}
</main>
<footer>irlingo sends infrared like a remote control, from Home Assistant, ESPHome or a
Raspberry Pi. Open source on <a href="{REPO}">GitHub</a>, under the GPL-3.0, with an
<a href="{up}api/">API reference</a> for its C++ library.
Remotes converted from the <a href="https://sourceforge.net/p/lirc-remotes/">LIRC remote database</a>
keep their origin in the remote file.</footer>
</body>
</html>
"""


def display(manufacturer: str) -> str:
    return manufacturer[:1].upper() + manufacturer[1:]


def describe(data: dict, manufacturer: str, name: str) -> str:
    """A description for people: the LIRC converter's "Sony_RM-ED011 (LIRC
    remote)" says no more than the name."""
    text = data.get("description", "")
    if text.endswith("(LIRC remote)"):
        return ""
    return text


def what(types: list[str]) -> str:
    names = [TYPE_NAMES.get(t, t).lower() for t in types if t != "other"]
    if not names:
        return "device"
    if names == ["air conditioner"]:
        return "air conditioner or heat pump"
    return " / ".join(names)


def quote_yaml(value: str) -> str:
    plain = (
        value.replace("_", "").replace("-", "").isalnum()
        and value.upper() not in {"ON", "OFF", "YES", "NO", "TRUE", "FALSE", "Y", "N"}
        and not value[:1].isdigit()
    )
    return value if plain else json.dumps(value)


def example_settings(features: dict) -> dict[str, str]:
    """Settings for an example command: a mode and a temperature someone would
    choose, else the first two features."""
    chosen = {}
    modes = list(features.get("mode", {}))
    for mode in ("COOL", "HEAT", "AUTO"):
        if mode in modes:
            chosen["mode"] = mode
            break
    temperatures = list(features.get("temperature", {}))
    if temperatures:
        chosen["temperature"] = "22" if "22" in temperatures else temperatures[len(temperatures) // 2]
    if chosen:
        return chosen
    return {name: next(iter(values)) for name, values in list(features.items())[:2]}


def remote_page(manufacturer: str, name: str, data: dict, photo: str | None, version: str) -> str:
    full = f"{manufacturer}/{name}"
    types = data.get("types", [])
    features = data.get("features", {})
    climate = "climate" in types and "key" not in features
    description = describe(data, manufacturer, name)
    kind = what(types)
    title = f"{display(manufacturer)} {name} infrared remote codes – irlingo"
    meta = (
        f"IR codes of the {display(manufacturer)} {name} remote for a {kind}: "
        f"send them from Home Assistant, ESPHome or a Raspberry Pi with irlingo."
    )
    tags = "".join(f'<span class="tag">{e(TYPE_NAMES.get(t, t))}</span>' for t in types)
    parts = [
        f'<p class="muted"><a href="../manufacturers.html">Manufacturers</a> › '
        f'<a href="index.html">{e(display(manufacturer))}</a></p>',
        f"<h1>{e(display(manufacturer))} {e(name)}{tags}</h1>",
        f'<p class="lead">{e(description) if description else "Remote control for a " + e(kind) + "."}</p>',
    ]
    if photo:
        parts.append(
            f'<p><img class="photo" src="{REPO}/blob/v{version}/{quote(photo)}?raw=true" '
            f'alt="The {e(display(manufacturer))} {e(name)} remote control"></p>'
        )

    if "key" in features:
        keys = list(features["key"])
        parts.append(f'<h2>Keys</h2><p class="keys">{"".join(f"<code>{e(k)}</code>" for k in keys)}</p>')
        first = next((k for k in keys if "POWER" in k.upper()), keys[0])
    else:
        rows = "".join(
            f"<tr><th>{e(f)}</th><td>{', '.join(e(v) for v in values)}</td></tr>" for f, values in features.items()
        )
        parts.append(f"<h2>Settings</h2><table>{rows}</table>")
        first = None
    freq = data.get("frequency")
    if freq:
        parts.append(f'<p class="muted">Carrier frequency {freq / 1000:g} kHz.</p>')

    parts.append("<h2>Home Assistant</h2>")
    parts.append(
        f'<p><a href="{HACS_URL}">Install irlingo from HACS</a>, restart Home Assistant, then '
        f'<a href="{ADD_URL}">add the irlingo integration</a> and choose '
        f"<b>{e(manufacturer)}</b>, <b>{e(full)}</b> and your infrared "
        "emitter, e.g. an IR blaster or ESP32 running ESPHome. "
        + (
            "It becomes a climate entity with its modes, temperatures and fan speeds."
            if climate
            else "Each key becomes a button, and a remote entity sends keys from automations."
        )
        + f' See <a href="{REPO}/blob/master/doc/home-assistant.md">irlingo in Home Assistant</a>.</p>'
    )

    parts.append("<h2>ESPHome</h2>")
    if climate:
        yaml = (
            f"irlingo:\n  - id: ac\n    remote: {full}\n\nclimate:\n  - platform: irlingo\n"
            f"    remote_id: ac\n    name: Air conditioner\n"
        )
    else:
        yaml = (
            f"irlingo:\n  - id: remote\n    remote: {full}\n\nbutton:\n  - platform: irlingo\n"
            f"    remote_id: remote\n    name: {e(quote_yaml(first))}\n"
            f"    features:\n      key: {e(quote_yaml(first))}\n"
        )
    parts.append(
        f"<pre>external_components:\n  - source: github://mortenmathiasen/irlingo@v{version}\n"
        f"    components: [irlingo]\n\n{yaml}</pre>"
    )
    parts.append(
        f"<p>With a <code>remote_transmitter</code> on the IR LED's pin, see "
        f'<a href="{REPO}/blob/master/doc/esphome.md">The irlingo ESPHome component</a>.</p>'
    )

    parts.append("<h2>Raspberry Pi</h2>")
    if first is not None:
        command = f"irlingo --remote {full} --feature key={first}"
    else:
        example = " ".join(f"--feature {f}={v}" for f, v in example_settings(features).items())
        command = f"irlingo --remote {full} {example}"
    parts.append(f"<pre>irlingo --remote {e(full)} --help\n{e(command)}</pre>")

    source = f"conf/remotes/{manufacturer}/{name}.json"
    parts.append(
        f'<h2>The remote file</h2><p><a href="{REPO}/blob/v{version}/{quote(source)}">'
        f"{e(source)}</a> in irlingo {e(version)}"
    )
    origin = data.get("source", {}).get("lirc-remotes")
    if origin:
        parts.append(f", converted from <code>{e(origin)}</code> in the LIRC remote database")
    parts.append(
        f'. Wrong or missing keys? <a href="{REPO}/issues/new">Open an issue</a> or '
        f'<a href="{REPO}/blob/master/doc/recording.md">record your remote</a>.</p>'
    )
    return page(title, meta, "\n".join(parts), 2, f"m/{quote(manufacturer)}/{quote(name)}.html")


def build(remotes_dir: Path, out: Path, version: str) -> int:
    if out.exists():
        shutil.rmtree(out)
    (out / "m").mkdir(parents=True)
    (out / "style.css").write_text(CSS)
    (out / ".nojekyll").write_text("")

    index = []
    by_manufacturer: dict[str, list[tuple[str, dict]]] = {}
    for path in sorted(remotes_dir.glob("*/*.json"), key=lambda p: (p.parent.name.lower(), p.stem.lower())):
        if path.name == "index.json":
            continue
        data = json.loads(path.read_text())
        by_manufacturer.setdefault(path.parent.name, []).append((path.stem, data))

    urls = ["index.html", "manufacturers.html", "install.html"]
    for manufacturer, remotes in by_manufacturer.items():
        folder = out / "m" / manufacturer
        folder.mkdir()
        items = []
        for name, data in remotes:
            photo = next(
                (
                    f"conf/remotes/{manufacturer}/{name}{ext}"
                    for ext in (".jpg", ".png")
                    if (remotes_dir / manufacturer / f"{name}{ext}").exists()
                ),
                None,
            )
            (folder / f"{name}.html").write_text(remote_page(manufacturer, name, data, photo, version))
            url = f"m/{quote(manufacturer)}/{quote(name)}.html"
            urls.append(url)
            types = data.get("types", [])
            description = describe(data, manufacturer, name)
            index.append({"m": manufacturer, "n": name, "t": types, "d": description, "u": url})
            tags = "".join(f'<span class="tag">{e(TYPE_NAMES.get(t, t))}</span>' for t in types)
            items.append(
                f'<li><a href="{quote(name)}.html">{e(name)}</a>{tags}'
                + (f'<br><span class="muted">{e(description)}</span>' if description else "")
                + "</li>"
            )
        count = len(remotes)
        body = (
            f'<p class="muted"><a href="../../manufacturers.html">Manufacturers</a></p>'
            f"<h1>{e(display(manufacturer))} infrared remotes</h1>"
            f'<p class="lead">{count} remote{"s" if count != 1 else ""} for '
            f"{e(display(manufacturer))} devices, ready to send with irlingo.</p>"
            f'<ul class="list">{"".join(items)}</ul>'
        )
        (folder / "index.html").write_text(
            page(
                f"{display(manufacturer)} infrared remote codes – irlingo",
                f"{count} {display(manufacturer)} IR remotes to send from Home Assistant, ESPHome or a Raspberry Pi.",
                body,
                2,
                f"m/{quote(manufacturer)}/",
            )
        )
        urls.append(f"m/{quote(manufacturer)}/")

    (out / "remotes.json").write_text(json.dumps(index, separators=(",", ":")))

    links = "".join(
        f'<li><a href="m/{quote(m)}/index.html">{e(display(m))}</a> <span class="muted">{len(r)}</span></li>'
        for m, r in by_manufacturer.items()
    )
    (out / "manufacturers.html").write_text(
        page(
            "Manufacturers – irlingo infrared remotes",
            f"Infrared remotes of {len(by_manufacturer)} manufacturers, ready to send with irlingo.",
            f'<h1>Manufacturers</h1><p class="lead">{len(index)} remotes of {len(by_manufacturer)} '
            f'manufacturers.</p><ul class="cols">{links}</ul>',
            0,
            "manufacturers.html",
        )
    )

    climate = sum(1 for r in index if "climate" in r["t"])
    chips = "".join(
        f'<button class="chip" data-type="{t}" aria-pressed="false">{e(n)}</button>' for t, n in TYPE_NAMES.items()
    )
    body = f"""<h1>Control your TV, air conditioner and more with infrared</h1>
<p class="lead">irlingo sends infrared like a remote control. It comes with {len(index)} remotes,
{climate} of them for air conditioners and heat pumps, and sends them from Home Assistant,
openHAB, ESPHome or a Raspberry Pi.</p>
<div class="ways">
<div><b>Home Assistant</b><a href="{HACS_URL}">Install from HACS</a>, add a remote, and send through an IR blaster,
a common microcontroller or a Broadlink. Air conditioners become thermostats. No emitter yet?
<a href="install.html">Install a ready-made one</a>.
<a href="{REPO}/blob/master/doc/home-assistant.md">How</a></div>
<div><b>openHAB</b>Thermostats and buttons in openHAB, through a microcontroller running ESPHome.
<a href="{REPO}/blob/master/doc/openhab.md">How</a></div>
<div><b>ESPHome</b>Put remotes on a common microcontroller, which then works with or
without Home Assistant. <a href="{REPO}/blob/master/doc/esphome.md">How</a></div>
<div><b>Raspberry Pi</b>The <code>irlingo</code> command, for scripts, cron and Node-RED.
<a href="{REPO}/blob/master/doc/installation.md">How</a></div>
</div>
<h2 id="search">Find your remote</h2>
<input type="search" id="q" placeholder="Manufacturer or model, e.g. Sony RM-ED011, Panasonic, Daikin"
 autocomplete="off" aria-label="Search the remotes">
<div class="chips">{chips}</div>
<div id="results"></div>
<p class="muted">Not there? Remotes of the same manufacturer often share codes, so try
another of its models. Or <a href="{REPO}/blob/master/doc/recording.md">record your remote</a>
with an ESP32 and two IR receivers, and share it for everyone.</p>
<p>Browse all <a href="manufacturers.html">{len(by_manufacturer)} manufacturers</a>.</p>
<script>const TYPES = {json.dumps(TYPE_NAMES)};{SEARCH_JS}</script>
"""
    (out / "index.html").write_text(
        page(
            "irlingo – infrared remotes for Home Assistant, ESPHome and Raspberry Pi",
            f"{len(index)} infrared remotes for TVs, receivers, air conditioners and heat pumps, "
            "to send from Home Assistant, ESPHome or a Raspberry Pi.",
            body,
            0,
            "",
        )
    )

    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{SITE}/{u}</loc></url>\n" for u in urls)
        + "</urlset>\n"
    )
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    return len(index)


def install_page(out: Path, version: str, firmware: Path | None) -> None:
    """install.html: irlingo's ready-made firmware for an IR blaster or an ESP32.

    With the release's firmware images in FIRMWARE, the ESP32's is copied to
    firmware/ with an ESP Web Tools manifest, so the page installs it from the
    browser; without them the page tells how to set the devices up by hand.
    """
    files = f"{REPO}/releases/download/v{version}"
    tuya_ug = f"irlingo-tuya-ir-blaster-{version}.ug.bin"
    tuya_uf2 = f"irlingo-tuya-ir-blaster-{version}.uf2"
    esp32 = f"irlingo-esp32-ir-{version}.factory.bin"
    ready = firmware is not None and all((firmware / f).exists() for f in (tuya_ug, tuya_uf2, esp32))
    guide = f"{REPO}/blob/master/doc"

    def after(hotspot: str, wifi: str) -> str:
        return f"""<p>Then:</p>
<ol>
<li><b>Wi-Fi.</b> {wifi}The device opens a hotspot named after itself, e.g. <code>{hotspot}</code>.
Join it with a phone; a page asks for your Wi-Fi network and its password.</li>
<li><b>Home Assistant</b> finds it: Settings → Devices &amp; services shows it as discovered. Click
<i>Add</i>; its infrared emitter and receiver show up.</li>
<li><b>Remotes.</b> <a href="{HACS_URL}">Install irlingo from HACS</a>, then
<a href="{ADD_URL}">add a remote</a>: choose it from the list, find it with a key press, or record it.</li>
</ol>
<p>The blue LED tells how far it has come: a fast blink while the hotspot is open, a slow blink while it
connects to Wi-Fi, steady until Home Assistant connects, then off.</p>
<p class="muted">ESPHome Builder shows the device as ready to <i>adopt</i>. That is only needed to change
its configuration later; the adopted configuration keeps using irlingo's, so it stays up to date.</p>"""

    if ready:
        (out / "firmware").mkdir()
        shutil.copy(firmware / esp32, out / "firmware" / esp32)
        manifest = {
            "name": "irlingo ESP32 IR",
            "version": version,
            "new_install_prompt_erase": True,
            "builds": [{"chipFamily": "ESP32", "parts": [{"path": esp32, "offset": 0}]}],
        }
        (out / "firmware" / "esp32-ir.json").write_text(json.dumps(manifest, indent=2) + "\n")
        blaster = f"""<p>Download <a href="{files}/{tuya_ug}">{tuya_ug}</a> into tuya-cloudcutter's
<code>custom-firmware</code> folder, run cloudcutter and choose that file instead of Kickstart.
Or, on a blaster that already runs
ESPHome Kickstart, open its web page and upload <a href="{files}/{tuya_uf2}">{tuya_uf2}</a>.</p>"""
        esp = """<p><script type="module" src="https://unpkg.com/esp-web-tools@10/dist/web/install-button.js?module">\
</script><esp-web-install-button manifest="firmware/esp32-ir.json"></esp-web-install-button></p>
<p class="muted">Installing from the browser needs Chrome or Edge on a computer, and the ESP32 on USB.
The button also sets up its Wi-Fi.</p>"""
    else:
        blaster = f"""<p>Release {e(version)} has no ready-made firmware yet: set the blaster up with
ESPHome and a configuration, see <a href="{guide}/tuya-ir-blaster.md">the guide</a>.</p>"""
        esp = f"""<p>Release {e(version)} has no ready-made firmware yet: set the ESP32 up with ESPHome,
see <a href="{guide}/home-assistant.md#setting-up-an-infrared-emitter">Setting up an infrared emitter</a>.</p>"""

    body = f"""<h1>Install an IR blaster or an ESP32</h1>
<p class="lead">irlingo's ready-made firmware turns a cheap Tuya IR blaster or an ESP32 into an infrared
emitter and receiver for Home Assistant, without writing any configuration. Home Assistant then sends
irlingo's remotes through it, and finds or records yours with its receiver.</p>

<h2>A Tuya IR blaster</h2>
<p>The round Tuya Wi-Fi blaster with a BK7231N chip (CB3S module, "irbox"): its IR LEDs on P7, its
receiver on P8. Its factory firmware is replaced over Wi-Fi with
<a href="https://github.com/tuya-cloudcutter/tuya-cloudcutter">tuya-cloudcutter</a>, without opening it,
see <a href="{guide}/tuya-ir-blaster.md">A Tuya IR blaster as emitter</a>.</p>
{blaster}
{after("ir-blaster-a1b2c3", "Not needed after Kickstart: the blaster keeps the network Kickstart had. ")}

<h2>An ESP32</h2>
<p>An ESP32 dev board with an IR LED circuit on GPIO4 (see
<a href="{guide}/hardware.md">Connecting an IR LED</a>) and an IR receiver module, e.g. a VS1838B or
TSOP38238, on GPIO27 (OUT; VS on 3.3 V, GND to GND). Optionally a TSMP98000 on GPIO14 measures
the carrier when recording remotes, wired as in <a href="{guide}/recording.md#wiring">Recording</a>.</p>
{esp}
{after("ir-esp32-a1b2c3", "Not needed if the install button set it up. ")}
"""
    (out / "install.html").write_text(
        page(
            "Install an IR blaster or ESP32 for Home Assistant – irlingo",
            "Ready-made firmware that turns a Tuya IR blaster or an ESP32 into an infrared emitter and "
            "receiver for Home Assistant, without any configuration.",
            body,
            0,
            "install.html",
        )
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--version", required=True, help="the irlingo release, e.g. 3.10.0")
    parser.add_argument("--remotes", type=Path, default=ROOT / "conf" / "remotes")
    parser.add_argument("-o", "--output", type=Path, default=Path("_site"))
    parser.add_argument("--firmware", type=Path, help="the release's ready-made firmware images, if any")
    args = parser.parse_args()
    version = args.version.removeprefix("v")
    count = build(args.remotes, args.output, version)
    install_page(args.output, version, args.firmware)
    print(f"{count} remotes written to {args.output}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
