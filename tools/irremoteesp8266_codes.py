#!/usr/bin/env python3
"""Write doc/irremoteesp8266-codes.md: the irlingo remote that sends what each
of IRremoteESP8266's air conditioner protocols, and each of their models,
sends.

usage: irremoteesp8266_codes.py [-o doc/irremoteesp8266-codes.md] [--check]

The remotes are found by their descriptions, which name the protocol and model
("with the FUJITSU_AC protocol (model ARRAH2E), as IRremoteESP8266 2.9.0 sends
it"); a protocol whose codes another irlingo remote already sends is in ALSO.
The protocols and models are those the recorder in tools/irremoteesp8266
knows for the library version below. With --check it fails when the page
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
PAGE = ROOT / "doc" / "irremoteesp8266-codes.md"
VERSION = "2.9.0"

# The library's air conditioners: (protocol, model, the recorder's name for it
# in tools/irremoteesp8266/capture.cpp)
PROTOCOLS = [
    ("LG", "GE6711AR2853M", "lg_ge6711ar2853m"),
    ("LG", "AKB75215403", "lg_akb75215403"),
    ("LG", "AKB74955603", "lg_akb74955603"),
    ("LG", "AKB73757604", "lg_akb73757604"),
    ("LG", "LG6711A20083V", "lg_lg6711a20083v"),
    ("COOLIX", None, "coolix"),
    ("DAIKIN", None, "daikin"),
    ("KELVINATOR", None, "kelvinator"),
    ("MITSUBISHI_AC", None, "mitsubishi_ac"),
    ("GREE", "YAW1F", "gree_yaw1f"),
    ("GREE", "YBOFB", "gree_ybofb"),
    ("GREE", "YX1FSF", "gree_yx1fsf"),
    ("ARGO", "SAC_WREM2", "argo_sac_wrem2"),
    ("ARGO", "SAC_WREM3", "argo_sac_wrem3"),
    ("TROTEC", None, "trotec"),
    ("TOSHIBA_AC", "A", "toshiba_ac_a"),
    ("TOSHIBA_AC", "B", "toshiba_ac_b"),
    ("FUJITSU_AC", "ARRAH2E", "fujitsu_ac_arrah2e"),
    ("FUJITSU_AC", "ARDB1", "fujitsu_ac_ardb1"),
    ("FUJITSU_AC", "ARREB1E", "fujitsu_ac_arreb1e"),
    ("FUJITSU_AC", "ARJW2", "fujitsu_ac_arjw2"),
    ("FUJITSU_AC", "ARRY4", "fujitsu_ac_arry4"),
    ("FUJITSU_AC", "ARREW4E", "fujitsu_ac_arrew4e"),
    ("MIDEA", None, "midea"),
    ("HAIER_AC", None, "haier_ac"),
    ("HITACHI_AC", None, "hitachi_ac"),
    ("HITACHI_AC1", "R_LT0541_HTA_A", "hitachi_ac1_r_lt0541_hta_a"),
    ("HITACHI_AC1", "R_LT0541_HTA_B", "hitachi_ac1_r_lt0541_hta_b"),
    ("HAIER_AC_YRW02", None, "haier_ac_yrw02"),
    ("WHIRLPOOL_AC", "DG11J13A", "whirlpool_ac_dg11j13a"),
    ("WHIRLPOOL_AC", "DG11J191", "whirlpool_ac_dg11j191"),
    ("SAMSUNG_AC", None, "samsung_ac"),
    ("ELECTRA_AC", None, "electra_ac"),
    *[("PANASONIC_AC", model, f"panasonic_ac_{model.lower()}") for model in ("LKE", "NKE", "DKE", "JKE", "CKP", "RKR")],
    ("LG2", None, "lg2"),
    ("DAIKIN2", None, "daikin2"),
    ("VESTEL_AC", None, "vestel_ac"),
    ("TECO", None, "teco"),
    ("TCL112AC", "TAC09CHSD", "tcl112ac_tac09chsd"),
    ("TCL112AC", "GZ055BE1", "tcl112ac_gz055be1"),
    ("MITSUBISHI_HEAVY_88", None, "mitsubishi_heavy_88"),
    ("MITSUBISHI_HEAVY_152", None, "mitsubishi_heavy_152"),
    ("DAIKIN216", None, "daikin216"),
    ("SHARP_AC", "A907", "sharp_ac_a907"),
    ("SHARP_AC", "A705", "sharp_ac_a705"),
    ("SHARP_AC", "A903", "sharp_ac_a903"),
    ("GOODWEATHER", None, "goodweather"),
    ("DAIKIN160", None, "daikin160"),
    ("NEOCLIMA", None, "neoclima"),
    ("DAIKIN176", None, "daikin176"),
    ("DAIKIN128", None, "daikin128"),
    ("AMCOR", None, "amcor"),
    ("DAIKIN152", None, "daikin152"),
    ("MITSUBISHI136", None, "mitsubishi136"),
    ("MITSUBISHI112", None, "mitsubishi112"),
    ("HITACHI_AC424", None, "hitachi_ac424"),
    ("DAIKIN64", None, "daikin64"),
    ("AIRWELL", None, "airwell"),
    ("DELONGHI_AC", None, "delonghi_ac"),
    ("CARRIER_AC64", None, "carrier_ac64"),
    ("HITACHI_AC344", None, "hitachi_ac344"),
    ("CORONA_AC", None, "corona_ac"),
    ("SANYO_AC", None, "sanyo_ac"),
    ("VOLTAS", "FULL", "voltas_full"),
    ("VOLTAS", "122LZF", "voltas_122lzf"),
    ("TRANSCOLD", None, "transcold"),
    ("TECHNIBEL_AC", None, "technibel_ac"),
    ("MIRAGE", "KKG9AC1", "mirage_kkg9ac1"),
    ("MIRAGE", "KKG29AC1", "mirage_kkg29ac1"),
    ("PANASONIC_AC32", None, "panasonic_ac32"),
    ("ECOCLIM", None, "ecoclim"),
    ("TRUMA", None, "truma"),
    ("HAIER_AC176", "V9014557_A", "haier_ac176_v9014557_a"),
    ("HAIER_AC176", "V9014557_B", "haier_ac176_v9014557_b"),
    ("TEKNOPOINT", None, "teknopoint"),
    ("KELON", None, "kelon"),
    ("TROTEC_3550", None, "trotec_3550"),
    ("SANYO_AC88", None, "sanyo_ac88"),
    ("RHOSS", None, "rhoss"),
    ("AIRTON", None, "airton"),
    ("HITACHI_AC264", None, "hitachi_ac264"),
    ("HITACHI_AC296", None, "hitachi_ac296"),
    ("HAIER_AC160", None, "haier_ac160"),
    ("BOSCH144", None, "bosch144"),
    ("YORK", None, "york"),
    ("EUROM", None, "eurom"),
]
# Protocols whose codes, for each mode, temperature and fan speed, another
# irlingo remote already sends: no second remote
ALSO = {
    "lg_akb75215403": "lg/hvac_lg_ge6711ar2853m",
    "lg_lg6711a20083v": "lg/hvac_lg_ge6711ar2853m",
    "coolix": "midea/hvac_midea",
    "daikin": "daikin/hvac_daikin",
    "kelvinator": "hyundai/hvac_hyundai",
    "gree_yaw1f": "noblex/hvac_noblex",
    "gree_ybofb": "hyundai/hvac_hyundai",
    "gree_yx1fsf": "hyundai/hvac_hyundai",
    "toshiba_ac_b": "toshiba/hvac_toshiba_a",
    "fujitsu_ac_arreb1e": "fujitsu/hvac_fujitsu_arrah2e",
    "fujitsu_ac_arjw2": "fujitsu/hvac_fujitsu_ardb1",
    "fujitsu_ac_arry4": "fujitsu/hvac_fujitsu_arrah2e",
    "panasonic_ac_lke": "panasonic/hvac_panasonic",
    "panasonic_ac_nke": "panasonic/hvac_panasonic",
    "panasonic_ac_dke": "panasonic/hvac_panasonic",
    "panasonic_ac_jke": "panasonic/hvac_panasonic",
    "panasonic_ac_ckp": "panasonic/hvac_panasonic",
    "panasonic_ac_rkr": "panasonic/hvac_panasonic",
    "lg2": "lg/hvac_lg_ge6711ar2853m",
    "tcl112ac_gz055be1": "tcl/hvac_tcl112ac_tac09chsd",
    "mitsubishi_heavy_88": "mitsubishi_heavy/hvac_mitsubishi_heavy_zj",
    "daikin160": "daikin/hvac_daikin_arc417",
    "daikin176": "daikin/hvac_daikin_brc",
    "delonghi_ac": "delonghi/hvac_delonghi",
    "teknopoint": "tcl/hvac_tcl112ac_tac09chsd",
}
# Why a protocol has no remote
WHY = {
    "york": "the library cannot send it as an air conditioner (IRac has no York case)",
}


def descriptions(directory=REMOTES):
    """The description of each air conditioner remote, by "folder/name"."""
    found = {}
    for path in sorted(directory.glob("*/hvac_*.json")):
        found[f"{path.parent.name}/{path.stem}"] = json.loads(path.read_text(encoding="utf-8")).get("description", "")
    return found


def protocol_remotes(described):
    """The remote of each recorder name, and whether it is one of its own: a
    {name: (remote, own)}, remote None for none."""
    found = {}
    for name, description in described.items():
        for protocol, model in re.findall(r"the (\w+) protocol(?: \(model (\w+)\))?, as IRremoteESP8266", description):
            found[(protocol, model or None)] = name
    remotes = {}
    for protocol, model, capture in PROTOCOLS:
        own = found.get((protocol, model))
        remotes[capture] = (own, True) if own else (ALSO.get(capture), False)
    return remotes


def markdown(described):
    """The page."""
    remotes = protocol_remotes(described)
    own = sum(1 for r, o in remotes.values() if r and o)
    have = sum(1 for r, _ in remotes.values() if r)
    lines = [
        "# IRremoteESP8266's air conditioners in irlingo",
        "",
        "Which irlingo remote sends what each air conditioner protocol of "
        "[IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266) sends, as of version "
        f"{VERSION}: {have} of the {len(PROTOCOLS)} protocols and models, {own} of them with a remote derived "
        "from the library, the others with another irlingo remote that sends the same codes "
        "for each mode, temperature and fan speed. "
        "This page is written by [tools/irremoteesp8266_codes.py](../tools/irremoteesp8266_codes.py) "
        "from the remotes' descriptions.",
        "",
        "The protocol names are the library's, which [Tasmota](https://tasmota.github.io/docs/Tasmota-IR/) "
        'also uses: the `Vendor` of an `IRhvac` command, e.g. `{"Vendor":"COOLIX"}`, is the protocol below. '
        "Where the library knows several models of a protocol, the model is the one it names. "
        "A Tasmota device with an IR LED can send irlingo's codes, see "
        "[Tasmota](home-assistant.md#tasmota).",
        "",
        "| Protocol | Model | irlingo remote |",
        "|----------|-------|----------------|",
    ]
    for protocol, model, capture in PROTOCOLS:
        remote, is_own = remotes[capture]
        cell = "none yet"
        if remote:
            cell = f"`{remote}`" + ("" if is_own else " (sends the same codes)")
        lines.append(f"| `{protocol}` | {f'`{model}`' if model else ''} | {cell} |")
    lines += [
        "",
        "A protocol without a remote: "
        + "; ".join(f"`{capture}`: {why}" for capture, why in WHY.items())
        + "; the others: ir2irlingo could not derive a remote that sends all their codes and stays small, "
        "e.g. where settings interact in more ways than a sample of codes shows. "
        "A remote recorded from the real remote control is welcome, see [Recording a remote](recording.md).",
        "",
        "How the remotes were derived: "
        "[Air conditioners from IRremoteESP8266](remotes.md#air-conditioners-from-irremoteesp8266).",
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
            print(f"{args.out} is not up to date: run tools/irremoteesp8266_codes.py", file=sys.stderr)
            return 1
        return 0
    args.out.write_text(text, encoding="utf-8")
    print(f"{args.out}: written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
