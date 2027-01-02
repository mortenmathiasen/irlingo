#!/usr/bin/env python3
"""Build irlingo's website from conf/remotes: a searchable list of the remotes,
a page per manufacturer and a page per remote, with its keys or settings and
how to send it from Home Assistant, ESPHome and the irlingo command; and the
pages for installing ready-made firmware and the irlingo command.

    tools/build_site.py --version 3.10.0 -o _site

The GitHub Pages workflow builds it for each release, so the pages show the
remotes that release has.
"""

import argparse
import html
import json
from pathlib import Path
import re
import shutil
import sys
from urllib.parse import quote

REPO = "https://github.com/mortenmathiasen/irlingo"
SITE = "https://mortenmathiasen.github.io/irlingo"
KOFI_URL = "https://ko-fi.com/mortenmathiasen"
MARKETPLACE_URL = (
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
<a href="{up}install.html">Install</a><a href="{up}record.html">Record</a><a href="{up}cli.html">Command line</a>\
<a href="{up}api/">API</a>\
<a href="{REPO}">GitHub</a></nav></header>
<main>
{body}
</main>
<footer>irlingo sends infrared like a remote control, from Home Assistant, ESPHome or a
Raspberry Pi. Open source on <a href="{REPO}">GitHub</a>, under the MIT License, with an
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
        f'<p><a href="{MARKETPLACE_URL}">Install irlingo from the marketplace</a>, restart Home Assistant, then '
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
    parts.append('<p class="muted">See <a href="../../cli.html">the irlingo command</a> for installing it.</p>')

    source = f"conf/remotes/{manufacturer}/{name}.json"
    parts.append(
        f'<h2>The remote file</h2><p><a href="{REPO}/blob/v{version}/{quote(source)}">'
        f"{e(source)}</a> in irlingo {e(version)}"
    )
    origin = data.get("source", {}).get("lirc-remotes")
    if origin:
        parts.append(f", converted from <code>{e(origin)}</code> in the LIRC remote database")
    smartir = data.get("source", {}).get("smartir")
    if smartir:
        parts.append(
            f", converted from <code>{e(smartir)}</code> of "
            '<a href="https://github.com/smartHomeHub/SmartIR">SmartIR</a> (MIT license)'
        )
    parts.append(
        f'. Wrong or missing keys? <a href="{REPO}/issues/new">Open an issue</a> or '
        f'<a href="../../record.html">record your remote</a>.</p>'
    )
    parts.append(
        f'<p class="muted">Did this remote work for you? <a href="{KOFI_URL}">Buy me a coffee</a> on Ko-fi, '
        "by card.</p>"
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

    urls = [
        "index.html",
        "manufacturers.html",
        "install.html",
        "record.html",
        "cli.html",
        "smartir.html",
        "smartir-codes.html",
        "esphome-codes.html",
        "irremoteesp8266-codes.html",
    ]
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
    # The count of remotes as a shields.io endpoint badge, for the README
    badge = {"schemaVersion": 1, "label": "remotes", "message": str(len(index)), "color": "41BDF5"}
    (out / "badge.json").write_text(json.dumps(badge) + "\n")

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
<div><b>Home Assistant</b><a href="{MARKETPLACE_URL}">Install from the marketplace</a>, add a remote,
and send through an IR blaster, a common microcontroller or a Broadlink. Air conditioners become
thermostats. No emitter yet?
<a href="install.html">Install a ready-made one</a>.
<a href="{REPO}/blob/master/doc/home-assistant.md">How</a></div>
<div><b>openHAB</b>Thermostats and buttons in openHAB, through a microcontroller running ESPHome.
<a href="{REPO}/blob/master/doc/openhab.md">How</a></div>
<div><b>ESPHome</b>Put remotes on a common microcontroller, which then works with or
without Home Assistant. <a href="{REPO}/blob/master/doc/esphome.md">How</a></div>
<div><b>Command line</b>The <code>irlingo</code> command on a Raspberry Pi, or on Windows, macOS and Linux
through a Pi or an ESPHome device: send, receive, record and find remotes from scripts, cron and Node-RED.
<a href="cli.html">How</a></div>
</div>
<h2 id="search">Find your remote</h2>
<input type="search" id="q" placeholder="Manufacturer or model, e.g. Sony RM-ED011, Panasonic, Daikin"
 autocomplete="off" aria-label="Search the remotes">
<div class="chips">{chips}</div>
<div id="results"></div>
<p class="muted">Not there? Remotes of the same manufacturer often share codes, so try
another of its models. Or <a href="record.html">record your remote</a>
with an IR blaster, an ESP32 or a Raspberry Pi, and share it for everyone.</p>
<p>Browse all <a href="manufacturers.html">{len(by_manufacturer)} manufacturers</a>.
Coming from SmartIR? See <a href="smartir.html">irlingo compared with SmartIR</a>.
Coming from ESPHome's IR climate platforms? See
<a href="esphome-codes.html">ESPHome's air conditioners in irlingo</a>; from Tasmota or
IRremoteESP8266? See <a href="irremoteesp8266-codes.html">IRremoteESP8266's air conditioners in irlingo</a>.</p>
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
<li><b>Remotes.</b> <a href="{MARKETPLACE_URL}">Install irlingo from the marketplace</a>, then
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


def record_page(out: Path) -> None:
    """record.html: recording a remote irlingo does not have, with every kind
    of receiver irlingo records from, from Home Assistant, the irlingo command
    or ESPHome and a PC."""
    guide = f"{REPO}/blob/master/doc"
    yes, no = "measured", "the manufacturer's, or 38 kHz"
    receivers = "".join(
        f"<tr><td>{device}</td><td>{where}</td><td>{carrier}</td><td>{wiring}</td></tr>"
        for device, where, carrier, wiring in (
            ('Tuya IR blaster with <a href="install.html">irlingo\'s firmware</a>', "Home Assistant", no,
             "none: flashed over Wi-Fi"),
            ('ESP32 with <a href="install.html">irlingo\'s firmware</a> and a TSOP receiver, e.g. a VS1838B',
             "Home Assistant", f"{yes} with a TSMP receiver on GPIO14", "jumper wires"),
            ('Raspberry Pi with irlingo: a TSOP or the ANAVI pHAT\'s receiver, and a TSMP for the carrier',
             '<a href="cli.html">the irlingo command</a>, and Home Assistant through irlingo --serve or SSH',
             f"{yes} with a TSMP receiver", "the pHAT on the header, or jumper wires"),
            ('An ESPHome device of your own, with <code>remote_receiver</code> and the IR/RF proxy',
             "Home Assistant", f"{yes} with a TSMP and irlingo's <code>ir_carrier</code> receiver", "your own"),
            ("Other ready-made ESPHome IR devices, the SMLIGHT SLZB-Ultima", "Home Assistant", no, "none"),
            ("Tuya IR blaster with ESPHome and ircapture", "ircapture on a PC", "38 kHz", "none"),
            ("Self-built recorder: an ESP32 with a TSOP and a TSMP receiver", "ircapture on a PC", yes,
             "a breadboard"),
        )
    )  # fmt: skip
    body = f"""<h1>Record a remote irlingo does not have</h1>
<p class="lead">irlingo records a remote from its own key presses, through an infrared receiver, and makes
an irlingo remote of it: for your own setup, and once shared, for everyone with the same remote.</p>
<p><b>Maybe you need not record.</b> <a href="index.html#search">Search irlingo's remotes</a> by manufacturer
and model. In Home Assistant, irlingo can also <a href="{guide}/home-assistant.md#finding-the-remote">find
the remote from a key you press</a>, and on a Raspberry Pi <code>sudo irlingo --identify</code> does the
same.</p>

<h2>The receivers</h2>
<p>Every receiver below records the marks and spaces of each code. The carrier frequency, which most
remotes send at 38 kHz but Sony at 40 and Philips at 36, needs a TSMP learning receiver, such as Vishay's
TSMP98000 or TSMP58000: it passes the carrier on instead of removing it, as a TSOP receiver does. Without
one, irlingo uses the manufacturer's carrier, which is right for nearly every remote.</p>
<table><tr><th>Receiver</th><th>Records from</th><th>Carrier</th><th>Wiring</th></tr>{receivers}</table>
<p class="muted">A Broadlink remote is an emitter in Home Assistant, but not a receiver: it learns codes
with its own <code>remote</code> entity, which irlingo does not record from.</p>

<h2>In Home Assistant</h2>
<p>With a few clicks, testing keys as you go: with a receiver above as an <i>IR receiver</i> entity, go to
Settings → Devices &amp; services → <a href="{ADD_URL}">Add integration → irlingo</a> → <i>Add a remote</i>
→ <i>Record a remote with an infrared receiver</i>. Choose the receiver and name the remote, then press
each key twice and name it. Air conditioners are recorded setting by setting. <i>Done: make the remote</i>
shows the carrier, makes the remote, and gives it a button per key. irlingo can also add missing keys
to one of its own remotes. Details: <a href="{guide}/home-assistant.md#recording-a-remote">Recording a
remote</a>.</p>

<h2>On a Raspberry Pi</h2>
<p>With <a href="cli.html">the irlingo command</a> and a <code>gpio-ir</code> overlay for each receiver:</p>
<pre>sudo irlingo --identify
sudo irlingo --record mybrand/my_tv --type tv --feature key=KEY_POWER,KEY_MUTE
sudo irlingo --record mybrand/heat_pump --feature mode=HEAT,COOL --feature temperature=16-30</pre>
<p><code>--record</code> asks for each key twice, or for each state of an air conditioner, finds the code
layout and checksums, and writes the remote, ready to send. Use an ordinary receiver for the timings and a
TSMP for the carrier: a TSMP alone loses the long marks of many remotes on the Pi. Details:
<a href="{guide}/recording.md#path-2-raspberry-pi">Path 2:
Raspberry Pi</a>.</p>

<h2>With ESPHome and a PC</h2>
<p>Without Home Assistant: an ESPHome device writes every code into its log, and ircapture on a Linux, macOS
or Windows PC records each button twice. ir2irlingo then makes the remote:</p>
<pre>tools/ircapture.py --config doc/examples/ircapture-esphome.yaml --device /dev/ttyUSB0 -o candles.jsonl
tools/ir2irlingo.py candles.jsonl --dutycycle 0.37 -o conf/remotes/mybrand/candles.json</pre>
<p>With a Tuya IR blaster, give <code>doc/examples/ircapture-tuya.yaml</code> and leave out
<code>--device</code>. The self-built recorder, an ESP32 with a TSOP and a TSMP receiver on a breadboard,
measures the carrier too. Details: <a href="{guide}/recording.md#path-3-esphome-and-a-pc">Path 3: ESPHome
and a PC</a>, <a href="{guide}/recording.md#a-self-built-recorder-with-ircapture">A self-built
recorder</a>.</p>

<h2>Share it</h2>
<p>Home Assistant's <i>Share the remote</i> and <code>irlingo --share</code> open a filled-in form; submitted,
it becomes an irlingo remote for everyone. Or open an issue or a pull request with the remote file, see
<a href="{guide}/recording.md#sharing-a-recorded-remote">Sharing a recorded remote</a>. The full guide, step by
step for each path: <a href="{guide}/recording.md">Recording a remote</a>.</p>
"""
    (out / "record.html").write_text(
        page(
            "Record an infrared remote – irlingo",
            "Record an infrared remote irlingo does not have: in Home Assistant with an IR blaster, an ESP32 "
            "or a Raspberry Pi, with the irlingo command on a Pi, or with ESPHome and a PC.",
            body,
            0,
            "record.html",
        )
    )


def cli_page(out: Path, version: str, remotes_dir: Path) -> None:
    """cli.html: the irlingo command on a Raspberry Pi and Linux, and on Windows and macOS through a
    Pi or an ESPHome device, from installing it to sending, receiving, recording, identifying and
    serving Home Assistant; the examples use remotes the release has."""
    files = f"{REPO}/releases/download/v{version}"
    guide = f"{REPO}/blob/master/doc"
    tv, aircon = "sony/RM-ED011", "panasonic/hvac_panasonic"
    aircons = len(list(remotes_dir.glob("*/hvac_*.json")))
    others = len(list(remotes_dir.glob("*/*.json"))) - aircons
    keys = list(json.loads((remotes_dir / f"{tv}.json").read_text())["features"]["key"])
    key = "KEY_POWER" if "KEY_POWER" in keys else keys[0]
    volume = "KEY_VOLUMEUP" if "KEY_VOLUMEUP" in keys else keys[-1]
    settings = example_settings(json.loads((remotes_dir / f"{aircon}.json").read_text())["features"])
    aircon_command = f"irlingo --remote {aircon} " + " ".join(f"--feature {f}={v}" for f, v in settings.items())
    packages = "".join(
        f'<tr><td><a href="{files}/irlingo_{version}_{arch}.deb"><code>irlingo_{version}_{arch}.deb</code></a></td>'
        f"<td>{e(models)}</td><td>{e(os_)}</td></tr>"
        for arch, models, os_ in (
            ("aarch64", "Pi 3, 4, 400, 5, 500, Zero 2 W", "64-bit"),
            ("armv7", "Pi 2, 3, 4, 400, Zero 2 W", "32-bit"),
            ("armv6", "Pi 1, Zero, Zero W, and every other model", "32-bit"),
        )
    )
    options = "".join(
        f"<tr><td><code>{e(option)}</code></td><td>{text}</td></tr>"
        for option, text in (
            ("--remote, -r REMOTE", "the remote: <code>manufacturer/model</code> as <code>--list</code> prints it, "
             "a unique file name, or a path to a JSON file"),
            ("--feature, -f NAME=VALUE", "a key or setting to send, once per feature, after <code>--remote</code>"),
            ("--remote REMOTE --help", "the keys or settings of that remote"),
            ("--list, -l", "every remote irlingo finds"),
            ("--transmitter, -t DEVICE", "the LIRC device of the IR LED, <code>/dev/lirc0</code> by default, "
             "or <code>IRLINGO_TRANSMITTER</code>"),
            ("--send-raw HZ DURATIONS", "any code without a remote: the carrier, then marks and spaces in µs"),
            ("--receive", "print every code an IR receiver picks up, one JSON line each"),
            ("--receiver, --carrier DEVICE", "the receivers for <code>--receive</code>; by default every one found"),
            ("--record MANUFACTURER/NAME", "record a remote, key by key or state by state"),
            ("--identify", "find the remotes that send the keys you press"),
            ("--share MANUFACTURER/NAME", "a link to share a recorded remote with everyone"),
            ("--serve", "serve the emitter and receiver to Home Assistant over HTTPS"),
            ("--fingerprint", "the fingerprint of <code>--serve</code>'s certificate"),
            ("--device, -d DEVICE", "send, receive, record or identify through a Pi or an ESPHome device on "
             "the network: a name from <code>--add-device</code>, or a URL"),
            ("--discover", "the Pis with <code>irlingo --serve</code> and the ESPHome devices on the network"),
            ("--add-device NAME URL", "name a device, keep its token or key and pin its certificate"),
            ("--devices, --remove-device NAME", "the devices added; forget one"),
            ("--verbose, -v LEVEL", "how much to log, from <code>TRACE</code> to <code>NOTHING</code>"),
        )
    )  # fmt: skip
    body = f"""<h1>The irlingo command</h1>
<p class="lead">On Linux with an IR LED, <code>irlingo</code> sends any of irlingo's remotes from the command
line, scripts, cron or Node-RED. With an IR receiver it also prints the codes it picks up, records your
own remotes, finds which remote a key belongs to, and serves as Home Assistant's infrared emitter and
receiver. It talks to the kernel's IR drivers (<code>/dev/lirc</code>): on a Raspberry Pi, an LED and
receivers on its GPIO pins; on another Linux computer, e.g. a USB IR transceiver. On Windows, macOS and
Linux it also works through <a href="#devices">a Pi or an ESPHome device on the network</a>.</p>

<h2>Install on a Raspberry Pi</h2>
<p>Download the package for your Pi from release {e(version)}; <code>dpkg --print-architecture</code> on the
Pi says which: <code>arm64</code> needs <code>aarch64</code>, <code>armhf</code> needs <code>armv7</code>
or <code>armv6</code>.</p>
<table><tr><th>Package</th><th>Raspberry Pi models</th><th>Raspberry Pi OS</th></tr>{packages}</table>
<pre>sudo apt install ./irlingo_{e(version)}_aarch64.deb</pre>
<p>Then enable the kernel's IR drivers in <code>/boot/firmware/config.txt</code>, with the GPIO pins of your
LED and receivers, and reboot:</p>
<pre>dtoverlay=gpio-ir-tx,gpio_pin=17   # the IR LED: /dev/lirc0
dtoverlay=gpio-ir,gpio_pin=18      # an IR receiver, for receiving and recording
dtoverlay=gpio-ir,gpio_pin=27      # a TSMP learning receiver, which also measures the carrier</pre>
<p>Only the LED is needed for sending. For recording use both receivers: the ordinary one gives the
timings, the TSMP the carrier, and filters the ordinary one's noise; a TSMP alone loses the long marks of
many remotes. Run irlingo with <code>sudo</code>, or add your user to the
<code>video</code> group. Wiring: <a href="{guide}/hardware.md#raspberry-pi">Raspberry Pi</a>; details:
<a href="{guide}/installation.md">Installation</a>.</p>

<h2>Install on another Linux computer</h2>
<p>Build it from source with CMake and a C compiler; it then uses any IR device the kernel has as
<code>/dev/lirc0</code>, <code>/dev/lirc1</code> and so on, with <code>--transmitter</code>,
<code>--receiver</code> and <code>--carrier</code> to choose them:</p>
<pre>git clone https://github.com/mortenmathiasen/irlingo.git && cd irlingo
cmake -B build && cmake --build build && sudo cmake --install build</pre>
<p>See <a href="{guide}/installation.md#building-from-source">Building from source</a>.</p>

<h2 id="devices">On Windows, macOS and Linux, through the network</h2>
<p>On any computer with Python, <code>irlingo</code> sends, receives, records and identifies through an
infrared emitter and receiver on the network: a Raspberry Pi with irlingo, through
<code>irlingo --serve</code> or SSH, or an ESPHome device such as a
<a href="{guide}/tuya-ir-blaster.md">Tuya IR blaster</a>, through ESPHome's encrypted API. The computer
has every remote and sends the codes.</p>
<pre>pipx install irlingo
irlingo --discover
irlingo --add-device stue esphome://ir-blaster.local
irlingo --device stue --remote {e(tv)} --feature key={e(key)}
irlingo --device stue --identify</pre>
<p>On Windows, <a href="{REPO}/releases/latest"><code>irlingo-{e(version)}-windows-x64.exe</code></a> from
the release needs no Python. <code>--add-device</code> asks for the device's token or encryption key,
keeps it in the system's keyring, and pins the Pi's certificate or SSH host key at the first
connection. See <a href="{guide}/cli-remote-devices.md">The irlingo command on Windows, macOS and
Linux</a>.</p>

<h2>Send a key</h2>
<pre>irlingo --remote {e(tv)} --help
sudo irlingo --remote {e(tv)} --feature key={e(key)}
for i in 1 2 3 4 5; do sudo irlingo -r {e(tv)} -f key={e(volume)}; sleep 0.3; done</pre>
<p>Each run is one press, with the repeats the remote sends. <a href="index.html#search">Find your remote</a>:
its page shows the command for it.</p>

<h2>Set an air conditioner</h2>
<p>An air conditioner's remote sends all its settings in every code, so one command sets everything:</p>
<pre>irlingo --remote {e(aircon)} --help
sudo {e(aircon_command)}</pre>
<p>The packages include irlingo's {aircons} air conditioner remotes; add others of the {others} other
remotes with <code>irlingo-remotes</code>, see <a href="{guide}/remotes.md">Managing remotes</a>.</p>

<h2>Receive and send raw codes</h2>
<pre>$ sudo irlingo --receive
Receiving from /dev/lirc1; press the remote's keys, Ctrl+C to stop
{{"timings": [9000, -4500, 560, -560, 560, -1690, 560], "measured_frequency": 38018, "measured_dutycycle": 0.34}}
$ sudo irlingo --send-raw 38000 9000,-4500,560,-560,560,-1690,560</pre>
<p>One JSON line per code, marks positive and spaces negative in µs; with a TSMP also the carrier. A
line can be sent back as it is. Other programs can read the lines, e.g.
<code>ssh pi@raspberrypi sudo irlingo --receive</code>.</p>

<h2>Record, identify and share a remote</h2>
<pre>sudo irlingo --identify
sudo irlingo --record mybrand/my_tv --type tv --feature key=KEY_POWER,KEY_MUTE
sudo irlingo --record mybrand/heat_pump --feature mode=HEAT,COOL --feature temperature=16-30
sudo irlingo --share mybrand/my_tv</pre>
<p><code>--identify</code> lists the remotes that send every key pressed so far, narrowing the list with
each key. <code>--record</code> asks for each key twice, or each state of an air conditioner, and makes
the remote, sendable at once. <code>--share</code> prints a link to a filled-in form that turns your
recording into a remote for everyone. They need Python 3, see
<a href="{guide}/recording.md#path-2-raspberry-pi">Recording on a Raspberry Pi</a>.</p>

<h2>Home Assistant's emitter and receiver</h2>
<p>The Pi can be an infrared emitter and receiver in Home Assistant, for every remote and for finding and
recording them there. Home Assistant reaches it in one of two ways:</p>
<ul>
<li><b>irlingo --serve</b>, as a service: Home Assistant finds the Pi by itself and asks for its token.
It answers only over HTTPS, with a certificate Home Assistant keeps at the first connection;
<code>sudo irlingo --fingerprint</code> prints it, to compare.
<pre>sudo cp /usr/share/irlingo/service/irlingo-serve.service /etc/systemd/system/
sudo systemctl enable --now irlingo-serve
sudo cp /usr/share/irlingo/service/irlingo.avahi.service /etc/avahi/services/irlingo.service
sudo cat /etc/irlingo/token</pre></li>
<li><b>SSH</b>: Home Assistant makes a key of its own, which the Pi lets run only irlingo's send and
receive commands.</li>
</ul>
<p>See <a href="{guide}/home-assistant.md#a-raspberry-pi">A Raspberry Pi</a> and
<a href="{guide}/usage.md#serving-home-assistant">Serving Home Assistant</a>.</p>

<h2>Options</h2>
<table><tr><th>Option</th><th>Meaning</th></tr>{options}</table>
<p>Everything else, from toggle bits to exit codes: <a href="{guide}/usage.md">Usage</a>.</p>
"""
    (out / "cli.html").write_text(
        page(
            "The irlingo command: infrared from the Raspberry Pi, Linux, Windows and macOS – irlingo",
            "Send, receive and record infrared remote codes with the irlingo command on a Raspberry Pi, or "
            "from Windows, macOS and Linux through a Pi or an ESPHome device, and use the Pi as Home "
            "Assistant's infrared emitter and receiver.",
            body,
            0,
            "cli.html",
        )
    )


# The docs that are pages of the website too
SITE_DOCS = {
    "smartir.md": "smartir.html",
    "smartir-codes.md": "smartir-codes.html",
    "esphome-codes.md": "esphome-codes.html",
    "irremoteesp8266-codes.md": "irremoteesp8266-codes.html",
}


def inline(text: str) -> str:
    """Markdown's inline marks in a line of doc/smartir.md, as HTML: code,
    bold, italics and links, the docs' relative links to the guide on GitHub."""
    out = []
    for part in re.split(r"(`[^`]+`)", text):
        if part.startswith("`") and part.endswith("`") and len(part) > 1:
            out.append(f"<code>{e(part[1:-1])}</code>")
            continue
        # \* is a star, not bold or italics
        part = e(part).replace("\\*", "\0")
        part = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", part)
        part = re.sub(r"\*(.+?)\*", r"<i>\1</i>", part)
        part = part.replace("\0", "*")

        def link(m: re.Match) -> str:
            url = m.group(2)
            if url in SITE_DOCS:
                url = SITE_DOCS[url]
            elif url.startswith("../"):
                url = f"{REPO}/blob/master/{url[3:]}"
            elif not re.match(r"https?:", url):
                url = f"{REPO}/blob/master/doc/{url}"
            return f'<a href="{url}">{m.group(1)}</a>'

        out.append(re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, part))
    return "".join(out)


def markdown(text: str) -> str:
    """The little Markdown the docs in SITE_DOCS use, as HTML: headings,
    paragraphs, tables and fenced code."""
    blocks, rows, para = [], [], []
    code: list[str] | None = None

    def flush() -> None:
        if para:
            blocks.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()
        if rows:
            head, body = rows[0], rows[2:]
            th = "".join(f"<th>{inline(c)}</th>" for c in head)
            tr = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body)
            blocks.append(f"<table><tr>{th}</tr>{tr}</table>")
            rows.clear()

    for line in text.splitlines():
        if code is not None:
            if line.startswith("```"):
                blocks.append(f"<pre><code>{e(chr(10).join(code))}</code></pre>")
                code = None
            else:
                code.append(line)
        elif line.startswith("```"):
            flush()
            code = []
        elif line.startswith("|"):
            if para:
                flush()
            rows.append([c.strip() for c in line.strip().strip("|").split("|")])
        elif not line.strip():
            flush()
        elif line.startswith("#"):
            flush()
            level = len(line) - len(line.lstrip("#"))
            blocks.append(f"<h{level}>{inline(line[level:].strip())}</h{level}>")
        else:
            if rows:
                flush()
            para.append(line.strip())
    flush()
    return "\n".join(blocks)


def remotes_linked(html: str) -> str:
    """A table's remotes ("folder/name" in a cell) linked to their pages."""
    return re.sub(
        r"<td><code>([^<\s/]+)/([^<\s/]+)</code></td>",
        lambda m: (
            f'<td><a href="m/{quote(m.group(1))}/{quote(m.group(2))}.html">'
            f"<code>{m.group(1)}/{m.group(2)}</code></a></td>"
        ),
        html,
    )


def esphome_page(out: Path) -> None:
    """esphome-codes.html: the irlingo remote of each of ESPHome's IR climate
    platforms and heatpumpir protocols, from doc/esphome-codes.md."""
    codes = remotes_linked(markdown((ROOT / "doc" / "esphome-codes.md").read_text()))
    (out / "esphome-codes.html").write_text(
        page(
            "ESPHome's air conditioners in irlingo – infrared remotes for ESPHome and Home Assistant",
            "The irlingo remote that sends what each of ESPHome's IR climate platforms and heatpumpir "
            "protocols sends, and how to move a climate entity to irlingo.",
            codes,
            0,
            "esphome-codes.html",
        )
    )


def irremoteesp8266_page(out: Path) -> None:
    """irremoteesp8266-codes.html: the irlingo remote of each of
    IRremoteESP8266's air conditioner protocols, from doc/irremoteesp8266-codes.md."""
    codes = remotes_linked(markdown((ROOT / "doc" / "irremoteesp8266-codes.md").read_text()))
    (out / "irremoteesp8266-codes.html").write_text(
        page(
            "IRremoteESP8266's air conditioners in irlingo – infrared remotes for ESPHome and Home Assistant",
            "The irlingo remote that sends what each of IRremoteESP8266's air conditioner protocols "
            "sends, also those Tasmota's IRhvac names.",
            codes,
            0,
            "irremoteesp8266-codes.html",
        )
    )


def smartir_page(out: Path) -> None:
    """smartir.html: irlingo compared with SmartIR, from doc/smartir.md; and
    smartir-codes.html, the irlingo remote of each SmartIR code file, from
    doc/smartir-codes.md, its remotes linked to their pages."""
    codes = remotes_linked(markdown((ROOT / "doc" / "smartir-codes.md").read_text()))
    (out / "smartir-codes.html").write_text(
        page(
            "SmartIR's code files in irlingo – infrared remotes in Home Assistant",
            "The irlingo remote that sends the codes of each SmartIR code file: air conditioners, TVs, fans "
            "and lights, for Home Assistant, ESPHome and the command line.",
            codes,
            0,
            "smartir-codes.html",
        )
    )
    body = markdown((ROOT / "doc" / "smartir.md").read_text())
    (out / "smartir.html").write_text(
        page(
            "irlingo compared with SmartIR – infrared remotes in Home Assistant",
            "irlingo or SmartIR for air conditioners, heat pumps and TVs in Home Assistant: codes built "
            "from the remote's protocol or recorded one by one, the IR blasters, setting up, and which suits you.",
            body,
            0,
            "smartir.html",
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
    cli_page(args.output, version, args.remotes)
    record_page(args.output)
    smartir_page(args.output)
    esphome_page(args.output)
    irremoteesp8266_page(args.output)
    print(f"{count} remotes written to {args.output}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
