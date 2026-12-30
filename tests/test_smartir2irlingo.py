"""tools/smartir2irlingo.py: SmartIR code files made from irlingo remotes
(their codes in each of SmartIR's formats) convert back to remotes sending
the same codes; files it cannot convert are reported with the reason."""

import base64
import contextlib
import io
import json
import os
from pathlib import Path
import random
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import irlingo_net  # noqa: E402
import smartir2irlingo as s  # noqa: E402
from test_irlingo_cli import nec  # noqa: E402

encoder = irlingo_net.integration_module("encoder")
WHYNTER = encoder.Remote(json.loads((ROOT / "conf/remotes/whynter/hvac_whynter.json").read_text()), "whynter")
MODES = {"heat": "HEAT", "cool": "COOL", "dry": "DRY", "fan_only": "FAN"}


def whynter(features: dict[str, str]) -> list[int]:
    return WHYNTER.timings(WHYNTER.encode(features))


def broadlink(timings: list[int]) -> bytes:
    """A Broadlink IR packet of the timings, in its units."""
    data = bytearray()
    for duration in map(abs, timings):
        units = round(duration / s.BROADLINK_UNIT)
        data += bytes([units]) if units < 256 else bytes([0, units >> 8, units & 0xFF])
    data += b"\x00\x0d\x05"  # the pause that ends every Broadlink code
    return bytes([0x26, 0, len(data) & 0xFF, len(data) >> 8]) + bytes(data)


def b64(timings: list[int]) -> str:
    return base64.b64encode(broadlink(timings)).decode()


def pronto(timings: list[int], frequency: int = 36700) -> str:
    code = 1_000_000 / (frequency * 0.241246)
    period = 1_000_000 / (1_000_000 / (round(code) * 0.241246))
    words = [round(abs(t) / period) for t in [*timings, -30000]]
    return " ".join(f"{w:04X}" for w in [0, round(code), len(words) // 2, 0, *words])


def climate(encode=b64, modes=("heat", "cool"), fans=("low", "high"), temperatures=(20, 21, 22), **extra) -> dict:
    """A SmartIR climate file of the Whynter remote's codes."""
    commands: dict = {"off": encode(whynter({"power": "OFF", "mode": "HEAT", "fan": "LOW", "temperature": "21"}))}
    for mode in modes:
        commands[mode] = {
            fan: {
                str(t): encode(whynter({"power": "ON", "mode": MODES[mode], "fan": fan.upper(), "temperature": str(t)}))
                for t in temperatures
            }
            for fan in fans
        }
    data = {
        "manufacturer": "Whynter",
        "supportedModels": ["ARC-110WD"],
        "supportedController": "Broadlink",
        "commandsEncoding": "Base64",
        "operationModes": list(modes),
        "fanModes": list(fans),
        "commands": commands,
    }
    data.update(extra)
    return data


class Files(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root = Path(self.dir.name)

    def file(self, data, platform="climate", name="1000.json") -> Path:
        path = self.root / "codes" / platform / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data if isinstance(data, str) else json.dumps(data))
        return path

    def converted(self, data, platform="climate") -> dict:
        report = s.convert(self.file(data, platform))
        self.assertEqual("converted", report["result"], report.get("reason"))
        return report

    def sends(self, remote: dict, features: dict[str, str], timings: list[int]) -> None:
        """The remote sends the timings for the features, within ir2irlingo's tolerance."""
        loaded = encoder.Remote(remote, "converted")
        sent = loaded.timings(loaded.encode(features))
        self.assertEqual(len(timings), len(sent), features)
        for a, b in zip(sent, timings, strict=True):
            self.assertLessEqual(abs(abs(a) - abs(b)), 0.2 * max(abs(a), abs(b)), features)


class TestClimate(Files):
    def test_broadlink(self):
        """Every combination of the file is a feature value, sent as recorded;
        the remote is an air conditioner, credited to SmartIR."""
        report = self.converted(climate())
        remote = report["remote"]
        self.assertEqual(["climate"], remote["types"])
        self.assertIn("SmartIR's climate/1000.json", remote["description"])
        self.assertEqual({"smartir": "climate/1000.json"}, remote["source"])
        self.assertEqual(38000, remote["frequency"])
        features = remote["features"]
        self.assertEqual({"ON", "OFF"}, set(features["power"]))
        self.assertEqual({"HEAT", "COOL"}, set(features["mode"]))
        self.assertEqual({"20", "21", "22"}, set(features["temperature"]))
        self.assertEqual({"LOW", "HIGH"}, set(features["fan"]))
        self.assertEqual((13, 0, 0), (report["codes"], report["glitches"], report["whole"]))
        for mode in ("HEAT", "COOL"):
            for fan in ("LOW", "HIGH"):
                for t in ("20", "21", "22"):
                    wanted = {"power": "ON", "mode": mode, "fan": fan, "temperature": t}
                    self.sends(remote, wanted, whynter(wanted))

    def test_formats(self):
        """ESPHome's and LOOKin's raw timings, Broadlink's Hex, Pronto (with its
        carrier) and a list of packets convert alike."""
        cases = [
            ("ESPHome", "Raw", lambda t: json.dumps(t), 38000),
            ("LOOKin", "Raw", lambda t: " ".join(map(str, t)), 38000),
            ("Broadlink", "Hex", lambda t: broadlink(t).hex(), 38000),
            ("Broadlink", "Pronto", pronto, 36700),
            ("Broadlink", "Base64", lambda t: [b64(t)], 38000),
        ]
        for controller, encoding, encode, frequency in cases:
            with self.subTest(controller=controller, encoding=encoding):
                data = climate(encode, supportedController=controller, commandsEncoding=encoding)
                remote = self.converted(data)["remote"]
                self.assertAlmostEqual(frequency, remote["frequency"], delta=200)
                wanted = {"power": "ON", "mode": "COOL", "fan": "HIGH", "temperature": "22"}
                self.sends(remote, wanted, whynter(wanted))

    def test_packets_sent_one_after_the_other(self):
        code, frequency = s.decode([b64([9000, -4500, 560]), b64([560, -560, 560])], "Broadlink", "Base64")
        self.assertIsNone(frequency)
        self.assertEqual(7, len(code))
        self.assertEqual(s.PACKET_GAP, code[3])

    def test_glitch_left_out(self):
        """A code an edge short, rare among codes of another length, is a
        recording glitch: left out, and its state built from the protocol."""
        data = climate()
        glitched = whynter({"power": "ON", "mode": "COOL", "fan": "HIGH", "temperature": "21"})
        data["commands"]["cool"]["high"]["21"] = b64(glitched[:40] + glitched[42:])
        report = self.converted(data)
        self.assertEqual(1, report["glitches"])
        wanted = {"power": "ON", "mode": "COOL", "fan": "HIGH", "temperature": "21"}
        self.sends(report["remote"], wanted, glitched)

    def test_odd_recording_among_many(self):
        """A code of the same length unlike the protocol of the others, one of
        few, is a recording with bits wrong: left out as a glitch."""
        data = climate(modes=("heat", "cool", "dry", "fan_only"), fans=("low", "high"), temperatures=range(18, 25))
        bad = whynter({"power": "ON", "mode": "DRY", "fan": "LOW", "temperature": "19"})
        bad[21] = -abs(bad[21]) * 3
        data["commands"]["dry"]["low"]["19"] = b64(bad)
        report = self.converted(data)
        self.assertEqual((56, 1, 0), (report["codes"], report["glitches"], report["whole"]))
        # built from the features, as the protocol has it
        wanted = {"power": "ON", "mode": "DRY", "fan": "LOW", "temperature": "19"}
        self.sends(report["remote"], wanted, whynter(wanted))

    def test_heat_cool_and_auto(self):
        """Both modes: heat_cool becomes HEAT_COOL, auto AUTO, which the
        climate entity tells apart; cold is SmartIR's other name for cool."""
        data = climate(modes=("heat", "cool"))
        data["commands"]["heat_cool"] = data["commands"].pop("heat")
        data["commands"]["auto"] = data["commands"]["cool"]
        data["commands"]["cold"] = data["commands"].pop("cool")
        names = [c["features"]["mode"] for c in s.climate_captures(data) if "mode" in c["features"]]
        self.assertEqual({"HEAT_COOL", "AUTO", "COOL"}, set(names))

    def test_swing(self):
        """Swing modes are a feature of their own."""
        data = climate(swingModes=["Off", "Swing"])
        for mode in ("heat", "cool"):
            for fan, temperatures in data["commands"][mode].items():
                data["commands"][mode][fan] = {"Off": temperatures, "Swing": temperatures}
        captures = s.climate_captures(data)
        self.assertEqual({"OFF", "SWING"}, {c["features"].get("swing") for c in captures if "swing" in c["features"]})
        self.assertEqual({"power": "OFF"}, captures[-1]["features"])

    def test_not_convertible(self):
        """Each kind of file irlingo cannot have, with the reason."""
        xiaomi = climate(supportedController="Xiaomi", commandsEncoding="Raw")
        radio = climate(lambda t: base64.b64encode(b"\xb2" + broadlink(t)[1:]).decode())
        same = climate()
        same["commands"]["Heat"] = same["commands"]["heat"]
        empty = climate()
        empty["commands"] = {"off": ""}
        mqtt = climate(supportedController="MQTT", commandsEncoding="Raw")
        too_long = climate()
        too_long["commands"]["heat"]["low"]["20"] = b64([*[560, -560] * 550, 560])
        unknown = climate(supportedController="Other", commandsEncoding="Raw")
        broken = climate()
        broken["commands"]["heat"]["low"]["20"] = "%%%"
        cases = [
            (xiaomi, "Xiaomi (Raw) cannot be decoded"),
            (radio, "not an infrared code (Broadlink type 0xb2"),
            (same, "modes of the same name"),
            (empty, "no codes of settings"),
            (mqtt, "MQTT"),
            (too_long, "more than irlingo sends (1024)"),
            (unknown, "codes of Other (Raw) cannot be decoded"),
            (broken, "too short to be one"),
            ("{not json", "cannot be read"),
            ("[1, 2]", "not a SmartIR code file"),
            ({"commands": "none"}, "no commands"),
        ]
        for data, reason in cases:
            with self.subTest(reason=reason):
                report = s.convert(self.file(data))
                self.assertEqual("not converted", report["result"])
                self.assertIn(reason, report["reason"])
        report = s.convert(self.file(climate(), platform="vacuum"))
        self.assertIn("not in a SmartIR platform's directory", report["reason"])

    def test_fahrenheit(self):
        """Temperatures above 40 are in °F: the remote says so."""
        data = climate(temperatures=(20, 21, 22))
        for mode in data["commands"].values():
            if isinstance(mode, dict):
                for fan, by_temperature in mode.items():
                    mode[fan] = {str(round(int(t) * 9 / 5 + 32)): code for t, code in by_temperature.items()}
        remote = self.converted(data)["remote"]
        self.assertEqual("F", remote["temperatureunit"])
        self.assertEqual({"68", "70", "72"}, set(remote["features"]["temperature"]))
        wanted = {"power": "ON", "mode": "HEAT", "fan": "LOW", "temperature": "70"}
        self.sends(remote, wanted, whynter({**wanted, "temperature": "21"}))

    def test_on_code_already_in_the_settings(self):
        """An on code whose power bits the settings' codes have already (as most
        of SmartIR's) adds nothing: no override, and every code as recorded."""
        data = climate()
        on = {"power": "ON", "mode": "HEAT", "fan": "LOW", "temperature": "21"}
        data["commands"]["on"] = b64(whynter(on))
        report = self.converted(data)
        remote = report["remote"]
        self.assertEqual((0, 13), (report["on_bits"], report["codes"]))
        self.assertNotIn("overrides", remote)
        self.assertNotIn("TURN_ON", remote["features"]["power"])
        self.assertNotIn("on code", remote["description"])
        self.sends(remote, on, whynter(on))

    def test_on_code_becomes_an_override(self):
        """Settings' codes without a power bit the on code has, which SmartIR
        sends first: an override of power ON adds it, so each code switches the
        unit on, here Whynter's own codes."""
        states = [
            {"power": "ON", "mode": m, "fan": f, "temperature": t}
            for m in ("HEAT", "COOL")
            for f in ("LOW", "HIGH")
            for t in ("20", "21", "22")
        ]
        codes = [whynter(st) for st in states]
        # A long space the same in every code: the settings' codes have it short
        bit = next(
            i for i in range(3, len(codes[0]), 2) if codes[0][i] < -1000 and all(c[i] == codes[0][i] for c in codes)
        )

        def without_bit(timings):
            return [*timings[:bit], -560, *timings[bit + 1 :]]

        data = climate()
        for st, code in zip(states, codes, strict=True):
            data["commands"][st["mode"].lower()][st["fan"].lower()][st["temperature"]] = b64(without_bit(code))
        data["commands"]["on"] = b64(codes[2])
        report = self.converted(data)
        remote = report["remote"]
        self.assertEqual(1, report["on_bits"])
        self.assertIn({"when": {"power": "ON"}}, [{"when": o["when"]} for o in remote["overrides"]])
        self.assertIn("untested on the unit", remote["description"])
        for st, code in zip(states, codes, strict=True):
            self.sends(remote, st, code)

    def test_on_code_of_its_own(self):
        """An on code of another frame is left out, as the description says."""
        data = climate()
        data["commands"]["on"] = b64([9000, -4500, *[560, -560] * 40, 560])
        report = self.converted(data)
        self.assertIsNone(report["on_bits"])
        self.assertIn("this remote has no such code", report["remote"]["description"])
        self.assertNotIn("TURN_ON", report["remote"]["features"]["power"])

    def test_whole_codes(self):
        """Codes that share no protocol are kept whole, one per combination,
        as overrides: the report counts them, and every code is sent."""
        rng = random.Random(3)
        data = climate()
        for mode in ("heat", "cool"):
            for fan in ("low", "high"):
                for t in ("20", "21", "22"):
                    length = rng.choice((20, 30, 40))
                    data["commands"][mode][fan][t] = b64(nec(rng.randrange(256))[: length * 2 + 1])
        report = self.converted(data)
        self.assertGreater(report["whole"], 2)
        for mode in ("heat", "cool"):
            code = s.decode(data["commands"][mode]["low"]["21"], "Broadlink", "Base64")[0]
            wanted = {"power": "ON", "mode": mode.upper(), "fan": "LOW", "temperature": "21"}
            self.sends(report["remote"], wanted, code)

    def test_sloppy_base64(self):
        """Characters after the padding, too much padding or none: the
        Broadlink packet is still read, as far as it says it goes."""
        code = b64([9000, -4500, 560, -560, 560])
        timings = s.decode(code, "Broadlink", "Base64")[0]
        for sloppy in (code + "v", code.rstrip("=") + "====", code.rstrip("="), " " + code + "\n"):
            with self.subTest(sloppy=sloppy):
                self.assertEqual(timings, s.decode(sloppy, "Broadlink", "Base64")[0])
        self.assertEqual(b"\x26\x00\x01", s.lenient_base64("JgAB" + "x"))

    def test_noise_before_the_code(self):
        """A pulse a Broadlink picked up before the code is dropped."""
        self.assertEqual([9000, 4500, 560], s.without_noise([263, 58581, 9000, 4500, 560]))
        self.assertEqual([9000, 4500, 560], s.without_noise([9000, 4500, 560]))

    def test_decode_errors(self):
        for value, reason in ((None, "without a code"), ([], "empty list"), (b64([9000]), "too short")):
            with self.subTest(reason=reason):
                with self.assertRaises(s.ConvertError) as caught:
                    s.decode(value, "Broadlink", "Base64")
                self.assertIn(reason, str(caught.exception))
        with self.assertRaises(s.ConvertError):
            s.broadlink(b"\x26\x00")
        with self.assertRaises(s.ConvertError):
            s.pronto("0100 006D 0001 0000 0010 0010")


class TestKeys(Files):
    def test_media_player(self):
        """A TV's commands, sources and digits are keys with irlingo's names."""
        commands = {
            "on": b64(nec(1)),
            "off": b64(nec(2)),
            "volumeUp": b64(nec(3)),
            "mute": b64(nec(4)),
            "NavUp": b64(nec(5)),
            "7": b64(nec(6)),
            "sources": {"HDMI 1": b64(nec(7)), "TV": b64(nec(8))},
            "empty": "",
        }
        data = {"manufacturer": "Philips", "supportedModels": ["32PFL"], "supportedController": "Broadlink",
                "commandsEncoding": "Base64", "commands": commands}  # fmt: skip
        remote = self.converted(data, "media_player")["remote"]
        self.assertEqual(["tv"], remote["types"])
        keys = set(remote["features"]["key"])
        self.assertEqual({"ON", "OFF", "KEY_VOLUMEUP", "KEY_MUTE", "KEY_UP", "KEY_7", "HDMI_1", "TV"}, keys)
        self.sends(remote, {"key": "KEY_VOLUMEUP"}, nec(3))

    def test_fan_and_light(self):
        fan = {"manufacturer": "Dyson", "supportedModels": ["AM07"], "supportedController": "ESPHome",
               "commandsEncoding": "Raw", "speed": ["low", "high"],
               "commands": {"off": json.dumps(nec(1)), "forward": {"low": json.dumps(nec(2))},
                            "reverse": {"low": json.dumps(nec(3))}, "oscillate": json.dumps(nec(4))}}  # fmt: skip
        remote = self.converted(fan, "fan")["remote"]
        self.assertEqual(["fan"], remote["types"])
        self.assertEqual({"OFF", "FORWARD_LOW", "REVERSE_LOW", "OSCILLATE"}, set(remote["features"]["key"]))
        light = {"manufacturer": "Toshiba", "supportedModels": ["NLE"], "supportedController": "Broadlink",
                 "commandsEncoding": "Base64",
                 "commands": {"on": b64(nec(1)), "off": b64(nec(1)), "brighten": b64(nec(2))}}  # fmt: skip
        remote = self.converted(light, "light")["remote"]
        self.assertEqual({"ON", "OFF", "BRIGHTEN"}, set(remote["features"]["key"]))

    def test_keys_not_convertible(self):
        data = {"manufacturer": "X", "supportedController": "Broadlink", "commandsEncoding": "Base64",
                "commands": {"on": ""}}  # fmt: skip
        self.assertIn("no commands with codes", s.convert(self.file(data, "light"))["reason"])
        data["commands"] = "none"
        self.assertIn("no commands", s.convert(self.file(data, "light"))["reason"])


class TestDuplicates(Files):
    def test_duplicates(self):
        """A remote sending the codes of one of irlingo's is left out, and of
        two SmartIR files of the same codes the one with more is kept, with
        the other's models."""
        known = self.root / "known" / "whynter"
        known.mkdir(parents=True)
        (known / "hvac_whynter.json").write_text((ROOT / "conf/remotes/whynter/hvac_whynter.json").read_text())
        (known / "broken.json").write_text("{")
        (known / "index.json").write_text("{}")
        reports = [self.converted(climate())]
        reports[0]["source"] = "climate/1.json"
        s.remove_duplicates(reports, self.root / "known")
        self.assertEqual(("duplicate", "whynter/hvac_whynter"), (reports[0]["result"], reports[0]["duplicate_of"]))
        bigger = self.converted(climate(temperatures=(20, 21, 22, 23)))
        bigger["source"] = "climate/2.json"
        smaller = self.converted(climate(supportedModels=["ARC-122"]))
        smaller["source"] = "climate/3.json"
        other = self.converted({"manufacturer": "X", "supportedModels": ["Y"], "supportedController": "Broadlink",
                                "commandsEncoding": "Base64", "commands": {"on": b64(nec(9))}}, "light")  # fmt: skip
        reports = [smaller, bigger, other]
        s.remove_duplicates(reports, None)
        self.assertEqual("smartir:climate/2.json", smaller["duplicate_of"])
        self.assertIn("; also ARC-122. Converted from", bigger["remote"]["description"])
        self.assertEqual("converted", other["result"])
        self.assertIsNone(s.duplicate_of(set(), {}))
        # A remote converted from SmartIR before is no duplicate of its own file
        earlier = self.root / "earlier" / "whynter"
        earlier.mkdir(parents=True)
        (earlier / "hvac_arc_110wd_smartir2.json").write_text(json.dumps(bigger["remote"]))
        again = [self.converted(climate(temperatures=(20, 21, 22, 23)))]
        s.remove_duplicates(again, self.root / "earlier")
        self.assertEqual("converted", again[0]["result"])


class TestNaming(unittest.TestCase):
    def test_names(self):
        self.assertEqual("mitsubishi_electric", s.slug("Mitsubishi Electric"))
        self.assertEqual("unknown", s.slug("—"))
        self.assertEqual("daikin", s.folder_of("Dalkin"))
        self.assertEqual("mitsubishi", s.folder_of("Mitsubishi Electric"))
        self.assertEqual("senville", s.folder_of("Senville (F-native, RG66A2/BGEFU1)"))
        self.assertEqual("korel", s.folder_of("KOREL"))
        self.assertEqual("unknown", s.folder_of(None))
        self.assertEqual("HDMI_1", s.key_name("HDMI 1"))
        self.assertEqual("VOL_PLUS", s.key_name("Vol+"))
        self.assertEqual("KEY", s.key_name("!"))
        report = {"source": "climate/1020.json", "platform": "climate", "models": ["CS-E12 JKDW"]}
        self.assertEqual("hvac_cs_e12_jkdw_smartir1020", s.name_of(report))
        self.assertEqual("remote_smartir7", s.name_of({"source": "fan/7.json", "platform": "fan", "models": []}))
        self.assertEqual(["audio"], s.device_types("media_player", {"supportedModels": ["HT-S100F Soundbar"]}))
        self.assertEqual(["projector"], s.device_types("media_player", {"supportedModels": ["Projector X"]}))
        self.assertEqual(["tv"], s.device_types("media_player", {"supportedModels": ["55UK"]}))

    def test_carrier_of_the_manufacturer(self):
        """A remote takes the carrier most of irlingo's remotes of its
        manufacturer and kind have, else 38 kHz."""
        self.assertEqual(36700, s.carrier_of("panasonic", True))
        self.assertEqual(38000, s.carrier_of("no_such_maker", True))
        with tempfile.TemporaryDirectory() as folder:
            for name, frequency in (("hvac_a", 40000), ("hvac_b", 40000), ("hvac_c", 38000), ("tv", 36000)):
                path = Path(folder) / "maker" / f"{name}.json"
                path.parent.mkdir(exist_ok=True)
                path.write_text(json.dumps({"frequency": frequency}))
            (Path(folder) / "maker" / "index.json").write_text("{}")
            (Path(folder) / "maker" / "broken.json").write_text("{")
            s.carriers.cache_clear()
            with mock.patch.object(s, "REMOTES", Path(folder)):
                self.assertEqual(40000, s.carrier_of("maker", True))
                self.assertEqual(36000, s.carrier_of("maker", False))
            s.carriers.cache_clear()


class TestCommand(Files):
    def test_main(self):
        """The remotes go in <manufacturer>/<model>.json, every file in the report."""
        good = self.file(climate(), name="1000.json")
        self.file(climate(supportedController="Xiaomi", commandsEncoding="Raw"), name="1001.json")
        out = self.root / "out"
        report = self.root / "report.jsonl"
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(0, s.main([str(good.parent), "-o", str(out), "--report", str(report), "-j", "2"]))
        self.assertTrue((out / "whynter" / "hvac_arc_110wd_smartir1000.json").is_file())
        lines = [json.loads(line) for line in report.read_text().splitlines()]
        self.assertEqual(["converted", "not converted"], [line["result"] for line in lines])
        self.assertIn("1 of 2 files converted", stderr.getvalue())
        self.assertIn("climate/1001.json: codes of Xiaomi (Raw) cannot be decoded", stderr.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(1, s.main([str(self.root / "codes" / "climate" / "1001.json"), "-o", str(out)]))
            self.assertEqual(0, s.main([str(self.root / "codes")]))
        self.file(climate(), name="1002.json")
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            s.main([str(good.parent), "-o", str(out), "--known", str(self.root / "none")])
        self.assertIn("climate/1002.json: the same codes as smartir:climate/1000.json", stderr.getvalue())
        page = self.root / "smartir.md"
        with contextlib.redirect_stderr(io.StringIO()):
            s.main([str(good.parent), "-o", str(out), "--known", str(self.root / "none"), "--markdown", str(page)])
        text = page.read_text()
        self.assertIn("| 1000 | Whynter | ARC-110WD | `whynter/hvac_arc_110wd_smartir1000` |", text)
        self.assertIn("| 1002 | Whynter | ARC-110WD | `whynter/hvac_arc_110wd_smartir1000` |", text)
        self.assertIn("| 1001 | Whynter | ARC-110WD | none: codes of Xiaomi (Raw) cannot be decoded |", text)
        self.assertIn("\\*", s.markdown([{"source": "fan/1.json", "platform": "fan", "models": ["A*"], "reason": "x"}]))
        os.chdir(ROOT)


if __name__ == "__main__":
    unittest.main()
