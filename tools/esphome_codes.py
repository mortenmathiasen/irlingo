#!/usr/bin/env python3
"""Write doc/esphome-codes.md: the irlingo remote that sends what each of
ESPHome's IR climate platforms, and each protocol of its heatpumpir platform,
sends.

usage: esphome_codes.py [-o doc/esphome-codes.md] [--check]

The remotes are found by their descriptions, which name the platform ("as the
gree_yan platform of ESPHome 2026.12.1") or the arduino-heatpumpir model ("as
the greeyan model of arduino-heatpumpir"); the platforms and protocols are
those of the ESPHome version below. With --check it fails when the page
differs from what it would write.

Only Python's standard library is needed.
"""

import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
REMOTES = ROOT / "conf" / "remotes"
PAGE = ROOT / "doc" / "esphome-codes.md"
ESPHOME = "2026.12.1"

# ESPHome's IR climate platforms: (platform, model, the recorder's name for it
# in tools/esphome_climate_ir/capture.cpp)
PLATFORMS = [
    ("airton", None, "airton"),
    ("ballu", None, "ballu"),
    ("coolix", None, "coolix"),
    ("daikin", None, "daikin"),
    ("daikin_arc", None, "daikin_arc"),
    ("daikin_brc", None, "daikin_brc"),
    ("delonghi", None, "delonghi"),
    ("emmeti", None, "emmeti"),
    ("friedrich", None, "friedrich"),
    ("fujitsu_general", "ARRAH2E", "fujitsu_general_arrah2e"),
    ("fujitsu_general", "ARREW4E", "fujitsu_general_arrew4e"),
    *[
        ("gree", model, "gree" if model == "generic" else f"gree_{model}")
        for model in ("generic", "yan", "yaa", "yac", "yac1fb9", "yb1fa", "yx1ff", "yag", "yaw1f", "yaa1fb8")
    ],
    ("hitachi_ac344", None, "hitachi_ac344"),
    ("hitachi_ac424", None, "hitachi_ac424"),
    ("islandaire", None, "islandaire"),
    ("midea_ir", None, "midea_ir"),
    ("mistral_ir", None, "mistral_ir"),
    ("mitsubishi", None, "mitsubishi"),
    ("noblex", None, "noblex"),
    *[
        ("panasonic_ir", model, f"panasonic_ir_{model.lower()}")
        for model in ("DKE", "JKE", "LKE", "NKE", "CKP", "RKR", "PKE")
    ],
    ("pd_pioneer_ir", None, "pd_pioneer_ir"),
    ("remko_ar715", None, "remko_ar715"),
    ("samsung", None, "samsung"),
    ("siemens_ira211", None, "siemens_ira211"),
    *[
        ("toshiba", model, "toshiba" if model == "GENERIC" else "toshiba_" + model.lower().replace("-", "_"))
        for model in (
            "GENERIC",
            "RAC-PT1411HWRU-C",
            "RAC-PT1411HWRU-F",
            "RAS-2819T",
            "RAS-B10N3KV2",
            "RAS-25J2KVSG-ND",
            "SEIYA",
        )
    ],
    ("whynter", None, "whynter"),
]
# Platforms that send what a remote of another source sends: the remote's
# description says so, and there is no second remote
ALSO = {
    "fujitsu_general_arrah2e": "fujitsu/hvac_fujitsu_awyz",
    "friedrich": "fujitsu/hvac_fujitsu_awyz",
    "panasonic_ir_pke": "panasonic/hvac_panasonic_jke",
    "toshiba_ras_b10n3kv2": "toshiba/hvac_toshiba_esphome",
}
# The protocols of ESPHome's heatpumpir platform
PROTOCOLS = [
    "aux",
    "ballu",
    "carrier_mca",
    "carrier_nqv",
    "daikin_arc417",
    "daikin_arc480",
    "daikin",
    "electroluxyal",
    "fuego",
    "fujitsu_awyz",
    "gree",
    "greeya",
    "greeyan",
    "greeyac",
    "greeyt",
    "greeyap",
    "hisense_aud",
    "hitachi",
    "hyundai",
    "ivt",
    "midea",
    "mitsubishi_fa",
    "mitsubishi_fd",
    "mitsubishi_fe",
    "mitsubishi_heavy_fdtc",
    "mitsubishi_heavy_zj",
    "mitsubishi_heavy_zm",
    "mitsubishi_heavy_zmp",
    "mitsubishi_heavy_kj",
    "mitsubishi_msc",
    "mitsubishi_msy",
    "mitsubishi_sez",
    "panasonic_ckp",
    "panasonic_dke",
    "panasonic_eke",
    "panasonic_jke",
    "panasonic_lke",
    "panasonic_nke",
    "samsung_aqv",
    "samsung_fjm",
    "sharp",
    "toshiba_daiseikai",
    "toshiba",
    "zhlt01",
    "nibe",
    "carrier_qlima_1",
    "carrier_qlima_2",
    "samsung_aqv12msan",
    "zhjg01",
    "airway",
    "bgh_aud",
    "panasonic_altdke",
    "philco_phs32",
    "vaillantvai8",
    "r51m",
]
# arduino-heatpumpir's model names that ESPHome spells otherwise
PROTOCOL_NAMES = {"greeyaa": "greeya", "mitsubishi_kj": "mitsubishi_heavy_kj", "carrier nqv": "carrier_nqv"}
# Written from Home Assistant's infrared-protocols, not compared with ESPHome
OTHER_SOURCE = {"tcl112": "tcl/hvac_tcl112", "whirlpool": "whirlpool/hvac_whirlpool_dg11j1_3a"}


def descriptions(directory=REMOTES):
    """The description of each air conditioner remote, by "folder/name"."""
    found = {}
    for path in sorted(directory.glob("*/hvac_*.json")):
        found[f"{path.parent.name}/{path.stem}"] = json.loads(path.read_text(encoding="utf-8")).get("description", "")
    return found


def platform_remotes(described):
    """The remote of each recorder name, or None."""
    found = {}
    for name, description in described.items():
        for capture in re.findall(r"as the (\S+) platform of ESPHome", description):
            found[capture] = name
    remotes = {}
    for _, _, capture in PLATFORMS:
        remotes[capture] = found.get(capture) or ALSO.get(capture)
    return remotes


def protocol_remotes(described):
    """The remote of each heatpumpir protocol, or None."""
    found = {}
    for name, description in described.items():
        match = re.search(r"as the (.+?) (?:model|protocol) of arduino-heatpumpir", description)
        if match:
            model = match.group(1).lower()
            found[PROTOCOL_NAMES.get(model, model)] = name
    return {protocol: found.get(protocol) for protocol in PROTOCOLS}


def cell(remote):
    return f"`{remote}`" if remote else "none yet"


def markdown(described):
    """The page."""
    platforms = platform_remotes(described)
    protocols = protocol_remotes(described)
    have = sum(1 for r in platforms.values() if r), sum(1 for r in protocols.values() if r)
    lines = [
        "# ESPHome's air conditioners in irlingo",
        "",
        f"Which irlingo remote sends what each of [ESPHome](https://esphome.io/)'s IR climate platforms "
        f"sends, and each protocol of its `heatpumpir` platform, as of ESPHome {ESPHOME}: {have[0]} of "
        f"{len(PLATFORMS)} platforms and models, and {have[1]} of {len(PROTOCOLS)} protocols. "
        "This page is written by [tools/esphome_codes.py](../tools/esphome_codes.py) from the remotes' descriptions.",
        "",
        "## Moving a climate entity to irlingo",
        "",
        "With irlingo's ESPHome component the same air conditioner is one entry under `irlingo:`, and its "
        "climate entity has the remote's settings, also those the ESPHome platform lacks. "
        "The remote is also in Home Assistant's irlingo integration and on the command line. "
        "The climate entity of an ESPHome platform, e.g.",
        "",
        "```yaml",
        "climate:",
        "  - platform: gree",
        "    model: yan",
        "    name: Living room",
        "    sensor: room_temperature",
        "```",
        "",
        "becomes, with the remote of the tables below:",
        "",
        "```yaml",
        "external_components:",
        "  - source: github://mortenmathiasen/irlingo",
        "    components: [irlingo]",
        "",
        "irlingo:",
        "  - id: living_room",
        "    remote: gree/hvac_gree_yan_esphome",
        "",
        "climate:",
        "  - platform: irlingo",
        "    remote_id: living_room",
        "    name: Living room",
        "    sensor: room_temperature",
        "```",
        "",
        "The `remote_transmitter` stays. See [ESPHome](esphome.md) for the component's settings, "
        "e.g. the version after `@`, and for mapping the remote's features to the climate entity.",
        "",
        "## IR climate platforms",
        "",
        "| Platform | Model | irlingo remote |",
        "|----------|-------|----------------|",
    ]
    for platform, model, capture in PLATFORMS:
        lines.append(f"| `{platform}` | {f'`{model}`' if model else ''} | {cell(platforms[capture])} |")
    lines += [
        "",
        "Without `model:`, `fujitsu_general` is `ARRAH2E`, `panasonic_ir` `JKE` and `toshiba` `GENERIC`; "
        "`gree` needs one.",
        "",
        "A platform without a remote: ir2irlingo could not derive one that sends all its codes; "
        "a remote recorded from the real remote control is welcome, see [Recording a remote](recording.md). "
        + "; ".join(
            f"irlingo's `{remote}` is written from Home Assistant's infrared-protocols instead, "
            f"and not compared with ESPHome's `{platform}` platform"
            for platform, remote in OTHER_SOURCE.items()
        )
        + ".",
        "",
        "## heatpumpir protocols",
        "",
        "ESPHome's `heatpumpir` platform sends with the "
        "[arduino-heatpumpir](https://github.com/ToniA/arduino-heatpumpir) library; "
        "its `protocol` names the air conditioner. irlingo's remotes send what the library sends.",
        "",
        "| Protocol | irlingo remote |",
        "|----------|----------------|",
    ]
    for protocol in PROTOCOLS:
        lines.append(f"| `{protocol}` | {cell(protocols[protocol])} |")
    lines += [
        "",
        "A protocol without a remote is one the recorder in [tools/heatpumpir](../tools/heatpumpir) does not "
        "record yet, though ESPHome uses the same library version, 1.0.42; "
        "see [Air conditioners supported by arduino-heatpumpir]"
        "(remotes.md#air-conditioners-supported-by-arduino-heatpumpir).",
        "",
    ]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("-o", "--out", type=Path, default=PAGE)
    parser.add_argument("--check", action="store_true", help="fail when the page is not up to date")
    args = parser.parse_args(argv)
    text = markdown(descriptions())
    if args.check:
        if not args.out.exists() or args.out.read_text(encoding="utf-8") != text:
            print(f"{args.out} is not up to date: run tools/esphome_codes.py", file=sys.stderr)
            return 1
        return 0
    args.out.write_text(text, encoding="utf-8")
    print(f"{args.out}: written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
