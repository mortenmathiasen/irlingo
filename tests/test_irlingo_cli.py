"""irlingo --record, --identify and --share (tools/irlingo_cli.py), with the
codes of a receiver given as lists instead of read from `irlingo --receive`."""

import contextlib
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import socket
import ssl
import sys
import tempfile
import threading
import unittest
from unittest import mock
import urllib.error
import urllib.request

import irlingo_cli as cli

ROOT = Path(__file__).resolve().parent.parent
PANASONIC = ROOT / "conf" / "remotes" / "panasonic" / "hvac_panasonic.json"


def nec(command, address=0x10):
    """An NEC code as a receiver gives it."""
    timings = [9000, -4500]
    for byte in (address, 0xFF ^ address, command, 0xFF ^ command):
        for bit in range(8):
            timings += [560, -1690 if (byte >> bit) & 1 else -560]
    return timings + [560]


def rc5(command, toggle):
    """An RC5 code (Manchester coded, 889 µs half bits), toggle bit as given."""
    bits = [1, 1, toggle] + [0, 0, 0, 0, 0] + [(command >> i) & 1 for i in range(5, -1, -1)]
    levels = []
    for bit in bits:
        levels += [-889, 889] if bit else [889, -889]
    timings = []
    for value in levels:
        if timings and (timings[-1] > 0) == (value > 0):
            timings[-1] += value
        else:
            timings.append(value)
    while timings and timings[0] < 0:
        timings.pop(0)
    if timings[-1] < 0:
        timings.pop()
    return timings


class FakeReceiver:
    """The codes, one per call of next(); then the receiver stops."""

    def __init__(self, codes, carrier=None):
        self.codes = [{"timings": code} | (carrier or {}) for code in codes]

    def next(self, since, timeout=cli.PRESS_TIMEOUT):
        if not self.codes:
            raise cli.CliError("the receiver stopped; see the message above")
        return self.codes.pop(0)

    def close(self):
        pass


def args(*argv):
    return cli.parser().parse_args(list(argv))


class Environment(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = Path(self.tmp.name) / "config"
        patcher = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.config)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.out = io.StringIO()
        redirect = contextlib.redirect_stdout(self.out)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)


class TestParsing(unittest.TestCase):
    def test_feature_values(self):
        self.assertEqual(("key", ["KEY_POWER", "KEY_MUTE"]), cli.feature_values("key=KEY_POWER, KEY_MUTE,KEY_POWER"))
        self.assertEqual(("temperature", ["16", "17", "18", "auto"]), cli.feature_values("temperature=16-18,auto"))
        self.assertEqual(("swing", ["30-20"]), cli.feature_values("swing=30-20"))
        for wrong in ("key", "key=", "=ON", "key=,"):
            with self.assertRaises(cli.CliError):
                cli.feature_values(wrong)

    def test_settings_plan(self):
        plan = cli.settings_plan([("mode", ["HEAT", "COOL"]), ("temperature", ["20", "21", "22"])])
        self.assertEqual(
            [
                {"mode": "HEAT", "temperature": "20"},
                {"mode": "COOL", "temperature": "20"},
                {"mode": "HEAT", "temperature": "21"},
                {"mode": "HEAT", "temperature": "22"},
            ],
            plan,
        )

    def test_remote_name(self):
        self.assertEqual(("generic", "my_tv"), cli.remote_name("my_tv"))
        self.assertEqual(("acme", "TV-1.2"), cli.remote_name("ACME/TV-1.2"))
        for wrong in ("acme/", "a b/c", "acme/../x", "../x"):
            with self.assertRaises(cli.CliError):
                cli.remote_name(wrong)

    def test_carrier(self):
        carrier = cli.Carrier()
        self.assertIsNone(carrier.measured())
        carrier.add({"measured_frequency": 36712, "measured_dutycycle": 0.41})
        carrier.add({"measured_frequency": 36790})
        carrier.add({"measured_frequency": 5})  # not a carrier
        carrier.add({"measured_frequency": 36650, "measured_dutycycle": 0.39})
        self.assertEqual((36700, 0.4), carrier.measured())
        only_frequency = cli.Carrier()
        only_frequency.add({"measured_frequency": 40000})
        self.assertEqual((40000, 0.5), only_frequency.measured())


class TestRecordKeys(Environment):
    def test_record_keys(self):
        receiver = FakeReceiver(
            [nec(0x40), [560, -560, 560], nec(0x40), nec(0x41), nec(0x42), nec(0x42)],
            {"measured_frequency": 37950, "measured_dutycycle": 0.33},
        )
        path = cli.record_remote(args("--record", "acme/tv", "-f", "key=KEY_POWER,KEY_MUTE", "--type", "tv"), receiver)
        self.assertEqual(self.config / "irlingo" / "remotes" / "acme" / "tv.json", path)
        remote = json.loads(path.read_text())
        self.assertEqual(["tv"], remote["types"])
        self.assertEqual(38000, remote["frequency"])
        self.assertEqual(0.33, remote["dutycycle"])
        self.assertEqual(["KEY_POWER", "KEY_MUTE"], list(remote["features"]["key"]))
        captures = path.with_suffix(".jsonl").read_text().splitlines()
        self.assertEqual("# acme tv, recorded on a Raspberry Pi, with irlingo --record", captures[0])
        self.assertEqual(2, len(captures) - 1)
        self.assertEqual(38000, json.loads(captures[1])["measured_frequency"])
        output = self.out.getvalue()
        self.assertIn("the two presses differ: KEY_MUTE a third time", output)
        self.assertIn("Carrier measured: 38000 Hz, duty cycle 33 %", output)
        self.assertIn("irlingo --share acme/tv", output)

        # The remote sends the codes recorded
        record, _, _ = cli.integration()
        encoder = sys.modules["irlingo_ha.encoder"]
        sent = encoder.Remote(remote)
        self.assertTrue(
            record.same_code(
                record.received_code(nec(0x42)), record.received_code(sent.timings(sent.encode({"key": "KEY_MUTE"})))
            )
        )

        # Recorded again only with --replace
        with self.assertRaisesRegex(cli.CliError, "exists"):
            cli.record_remote(args("--record", "acme/tv", "-f", "key=KEY_POWER"), FakeReceiver([]))

    def test_toggle_bit(self):
        receiver = FakeReceiver([rc5(12, 0), rc5(12, 1), rc5(12, 0), rc5(13, 1), rc5(13, 1)])
        path = cli.record_remote(
            args("--record", "rc5tv", "-f", "key=KEY_POWER,KEY_MUTE", "--frequency", "36000"), receiver
        )
        self.assertEqual(self.config / "irlingo" / "remotes" / "generic" / "rc5tv.json", path)
        remote = json.loads(path.read_text())
        self.assertIn("toggle", remote)
        self.assertEqual(36000, remote["frequency"])
        self.assertEqual(["other"], remote["types"])
        self.assertIn("KEY_POWER: two codes, sent in turn", self.out.getvalue())
        self.assertIn("not measured", self.out.getvalue())

    def test_three_different_presses(self):
        receiver = FakeReceiver([nec(1), nec(2), nec(3), nec(4), nec(4)])
        cli.record_remote(args("--record", "x/y", "-f", "key=A"), receiver)
        self.assertIn("three different codes: press A again, twice", self.out.getvalue())

    def test_part_received(self):
        partial = nec(5)[:30]
        receiver = FakeReceiver([partial, nec(5), nec(5)])
        path = cli.record_remote(args("--record", "x/part", "-f", "key=A"), receiver)
        self.assertTrue(path.is_file())

    def test_sony_taps_and_holds(self):
        """A Sony remote sends a quick tap once or twice, a longer press three
        times or more: the presses agree, and every key is sent three times."""

        def sony(command, frames):
            frame = [2400, -600]
            for bit in range(12):
                frame += [1200 if (command >> bit) & 1 else 600, -600]
            code = []
            for _ in range(frames):
                code += frame[:-1] + [-25000]
            return code[:-1]

        receiver = FakeReceiver(
            [sony(0x90, 1), sony(0x90, 4), sony(0x91, 2), sony(0x91, 1), sony(0x92, 1), sony(0x92, 1)]
        )
        path = cli.record_remote(args("--record", "sony/tv", "-f", "key=A,B,C"), receiver)
        self.assertNotIn("differ", self.out.getvalue())
        remote = cli.integration()[0]
        encoder = sys.modules["irlingo_ha.encoder"]
        made = encoder.Remote(json.loads(path.read_text()), "sony/tv")
        for key in "ABC":
            self.assertEqual(77, len(made.timings(made.encode({"key": key}))), key)
        self.assertIsNotNone(remote)

    def test_extra_press_of_the_last_key(self):
        """The last key pressed once too often does not become the next key."""
        receiver = FakeReceiver([nec(1), nec(1), nec(1), nec(2), nec(2)])
        path = cli.record_remote(args("--record", "x/extra", "-f", "key=A,B"), receiver)
        self.assertIn("that was A, recorded already: press B", self.out.getvalue())
        keys = json.loads(path.read_text())["features"]["key"]
        self.assertNotEqual(keys["A"], keys["B"])

    def test_receiver_stops(self):
        with self.assertRaisesRegex(cli.CliError, "receiver stopped"):
            cli.record_remote(args("--record", "x/z", "-f", "key=A,B"), FakeReceiver([nec(1), nec(1)]))
        self.assertFalse((self.config / "irlingo" / "remotes" / "x" / "z.json").exists())

    def test_wrong_features(self):
        with self.assertRaisesRegex(cli.CliError, "needs the keys or settings"):
            cli.record_remote(args("--record", "x/z"), FakeReceiver([]))
        with self.assertRaisesRegex(cli.CliError, "each feature once"):
            cli.record_remote(args("--record", "x/z", "-f", "key=A", "-f", "key=B"), FakeReceiver([]))


class TestRecordSettings(Environment):
    def test_record_settings(self):
        record, _, _ = cli.integration()
        encoder = sys.modules["irlingo_ha.encoder"]
        panasonic = encoder.Remote(json.loads(PANASONIC.read_text()))
        base = {"mode": "HEAT", "temperature": "21", "fan": "AUTO"}
        features = [("mode", ["HEAT", "COOL"]), ("temperature", ["21", "22", "23"]), ("fan", ["AUTO", "FAST"])]
        states = cli.settings_plan(features)

        def sent(state):
            return panasonic.timings(panasonic.encode(base | state))

        receiver = FakeReceiver([[560, -560, 560]] + [sent(state) for state in states])
        path = cli.record_remote(
            args(
                "--record",
                "panasonic/my_heat_pump",
                "-f",
                "mode=HEAT,COOL",
                "-f",
                "temperature=21-23",
                "-f",
                "fan=AUTO,FAST",
                "--frequency",
                "36700",
            ),
            receiver,
        )
        remote = json.loads(path.read_text())
        self.assertEqual(["climate"], remote["types"])
        self.assertEqual({"mode", "temperature", "fan"}, set(remote["features"]))
        derived = encoder.Remote(remote)
        for state in states:
            received = record.received_settings(sent(state))
            self.assertTrue(
                record.same_code(received, record.received_settings(derived.timings(derived.encode(state))))
            )
        captures = path.with_suffix(".jsonl").read_text()
        self.assertTrue(record.is_settings(captures))
        self.assertIn("Set mode COOL, temperature 21, fan AUTO (2 of 5)", self.out.getvalue())

    def test_generic_settings_type(self):
        record, _, _ = cli.integration()
        encoder = sys.modules["irlingo_ha.encoder"]
        panasonic = encoder.Remote(json.loads(PANASONIC.read_text()))
        modes = ["HEAT", "COOL", "AUTO"]
        receiver = FakeReceiver([panasonic.timings(panasonic.encode({"mode": m})) for m in modes])
        path = cli.record_remote(
            args("--record", "x/fanlike", "-f", "mode=" + ",".join(modes), "--type", "fan"), receiver
        )
        self.assertEqual(["fan"], json.loads(path.read_text())["types"])


class TestIdentify(Environment):
    def test_identify(self):
        cli.record_remote(
            args("--record", "acme/tv", "-f", "key=KEY_POWER,KEY_MUTE"),
            FakeReceiver([nec(0x40), nec(0x40), nec(0x41), nec(0x41)]),
        )
        self.out.truncate(0)
        receiver = FakeReceiver([nec(0x41), nec(0x77, 0x99)], {"measured_frequency": 38000})
        with mock.patch.dict(os.environ, {"IRLINGO_DATADIR": str(ROOT / "tests" / "fixtures")}):
            self.assertEqual(0, cli.identify(args("--identify"), receiver))
        output = self.out.getvalue()
        self.assertIn("1 remote sent every key so far (carrier 38000 Hz):\n  acme/tv  KEY_MUTE", output)
        self.assertIn("No remote sends this code (carrier 38000 Hz), 67 marks and spaces", output)

    def test_nothing_found(self):
        cli.record_remote(args("--record", "acme/tv", "-f", "key=KEY_POWER"), FakeReceiver([nec(1), nec(1)]))
        self.assertEqual(1, cli.identify(args("--identify"), FakeReceiver([nec(9)])))

    def test_many_found(self):
        for name in ("a", "b", "c"):
            cli.record_remote(args("--record", f"acme/{name}", "-f", "key=K"), FakeReceiver([nec(1), nec(1)]))
        self.out.truncate(0)
        self.assertEqual(0, cli.identify(args("--identify", "--limit", "2"), FakeReceiver([nec(1)])))
        self.assertIn("and 1 more; press another key", self.out.getvalue())

    def test_narrowed_down(self):
        # acme/a and acme/b send K1, only acme/b sends K2 too
        cli.record_remote(args("--record", "acme/a", "-f", "key=K1"), FakeReceiver([nec(1), nec(1)]))
        cli.record_remote(args("--record", "acme/b", "-f", "key=K1,K2"), FakeReceiver([nec(1), nec(1), nec(2), nec(2)]))
        cli.record_remote(args("--record", "acme/c", "-f", "key=K3"), FakeReceiver([nec(3), nec(3)]))
        self.out.truncate(0)
        self.out.seek(0)
        codes = [nec(1), nec(1), nec(1), nec(2), nec(3)]
        self.assertEqual(0, cli.identify(args("--identify"), FakeReceiver(codes)))
        output = self.out.getvalue()
        self.assertEqual(1, output.count("2 remotes sent every key so far"))  # the repeats change nothing
        self.assertIn("1 remote sent every key so far:\n  acme/b  K1, K2", output)
        self.assertIn("None of the 1 remote found so far sends this code; starting again", output)
        self.assertIn("1 remote sent every key so far:\n  acme/c  K3", output)

    def test_no_remotes(self):
        with (
            mock.patch.object(cli, "remote_directories", return_value=[]),
            self.assertRaisesRegex(cli.CliError, "no remotes installed"),
        ):
            cli.identify(args("--identify"), FakeReceiver([]))

    def test_key_name(self):
        self.assertEqual("key 3", cli.key_name(Path(self.tmp.name) / "missing.json", 2))


class TestShare(Environment):
    def test_share(self):
        cli.record_remote(
            args("--record", "acme/tv", "-f", "key=KEY_POWER,KEY_MUTE", "--type", "tv"),
            FakeReceiver([nec(0x40), nec(0x40), nec(0x41), nec(0x41)]),
        )
        url = cli.share(args("--share", "acme/tv"))
        self.assertTrue(url.startswith(cli.integration()[2].SHARE_URL + "&title=Recorded%20remote:%20acme%20tv"))
        self.assertIn("&type=tv&", url)
        self.assertIn("&buttons=KEY_POWER:%20%0AKEY_MUTE:%20", url)
        self.assertIn("&captures=", url)
        self.assertIn("types:%20tv", url)
        self.assertNotIn("attach", self.out.getvalue())

    def test_share_too_long(self):
        cli.record_remote(args("--record", "acme/tv", "-f", "key=KEY_POWER"), FakeReceiver([nec(1), nec(1)]))
        share = cli.integration()[2]
        with mock.patch.object(share, "MAX_URL", 100):
            url = cli.share(args("--share", "acme/tv"))
        self.assertNotIn("captures=", url)
        self.assertIn("attach", self.out.getvalue())

    def test_share_not_recorded(self):
        with self.assertRaisesRegex(cli.CliError, "was not recorded with irlingo --record"):
            cli.share(args("--share", "acme/none"))


class TestMain(Environment):
    def test_errors(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(1, cli.main(["--share", "acme/none"]))
        self.assertIn("irlingo: acme/none was not recorded", err.getvalue())

    def test_receiver_command(self):
        stub = Path(self.tmp.name) / "stub.py"
        stub.write_text(
            "import json, time\n"
            f"for code in {[nec(1), nec(1)]!r}:\n"
            "    time.sleep(0.3)\n"
            "    print('not json')\n"
            "    print(json.dumps({'timings': code}), flush=True)\n"
        )
        receiver = cli.Receiver(None, None, [sys.executable, str(stub)])
        try:
            path = cli.record_remote(args("--record", "acme/stub", "-f", "key=K"), receiver)
            self.assertTrue(path.is_file())
            with self.assertRaisesRegex(cli.CliError, "receiver stopped"):
                receiver.next(0, timeout=5)
            with self.assertRaisesRegex(cli.CliError, "receiver stopped"):
                receiver.next(0, timeout=5)
        finally:
            receiver.close()

    def test_receiver_timeout(self):
        receiver = cli.Receiver(None, None, [sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            with self.assertRaisesRegex(cli.CliError, "no code received in 0 seconds"):
                receiver.next(0, timeout=0.2)
        finally:
            receiver.close()

    def test_receiver_missing(self):
        with self.assertRaisesRegex(cli.CliError, "cannot run"):
            cli.Receiver(None, None, ["/nonexistent/irlingo"])

    def stub_irlingo(self, codes):
        """An irlingo command whose --receive prints these codes, and which
        notes its other runs in calls.txt."""
        stub = Path(self.tmp.name) / "irlingo"
        calls = Path(self.tmp.name) / "calls.txt"
        stub.write_text(
            f"#!{sys.executable}\n"
            "import json, sys, time\n"
            "if sys.argv[1:2] == ['--receive']:\n"
            f"    for code in {codes!r}:\n"
            "        time.sleep(0.3)\n"
            "        print(json.dumps({'timings': code}), flush=True)\n"
            "    sys.exit(0)\n"
            f"open({str(calls)!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n"
        )
        stub.chmod(0o755)
        return stub, calls

    def test_main_record_and_identify(self):
        stub, calls = self.stub_irlingo([nec(1), nec(1)])
        with mock.patch.dict(os.environ, {"IRLINGO": str(stub)}):
            self.assertEqual(0, cli.main(["--record", "acme/main", "-f", "key=K", "--no-test"]))
            self.assertEqual(0, cli.main(["--identify", "--receiver", "/dev/lirc1"]))
        self.assertIn("acme/main  K", self.out.getvalue())
        self.assertFalse(calls.exists())

    def test_try_the_remote(self):
        stub, calls = self.stub_irlingo([nec(1), nec(1)])
        with (
            mock.patch.dict(os.environ, {"IRLINGO": str(stub)}),
            mock.patch.object(cli.sys.stdin, "isatty", return_value=True),
            mock.patch("builtins.input", return_value=""),
        ):
            cli.main(["--record", "acme/tried", "-f", "key=K", "-t", "/dev/lirc2"])
        self.assertEqual("--remote acme/tried --feature key=K --transmitter /dev/lirc2\n", calls.read_text())
        self.assertIn("Sent. Did the device react?", self.out.getvalue())

        # Settings send the first state; no answer sends nothing
        self.enterContext(mock.patch.dict(os.environ, {"IRLINGO": str(stub)}))
        with mock.patch("builtins.input", return_value="n"):
            cli.test_send("acme", "heat", [("mode", ["HEAT"]), ("temperature", ["21"])], False, args("--list"))
        with mock.patch("builtins.input", return_value="y"):
            cli.test_send("acme", "heat", [("mode", ["HEAT"]), ("temperature", ["21"])], False, args("--list"))
        self.assertTrue(calls.read_text().endswith("--remote acme/heat --feature mode=HEAT --feature temperature=21\n"))

    def test_cannot_derive(self):
        record, _, _ = cli.integration()
        with (
            mock.patch.object(record, "derive_remote", side_effect=record.RecordError("odd")),
            self.assertRaisesRegex(cli.CliError, "cannot make a remote of these codes: odd"),
        ):
            cli.record_remote(args("--record", "x/odd", "-f", "key=A"), FakeReceiver([nec(1), nec(1)]))

    def test_interrupted(self):
        with mock.patch.object(cli, "share", side_effect=KeyboardInterrupt):
            self.assertEqual(130, cli.main(["--share", "acme/tv"]))

    def test_modules_missing(self):
        with (
            mock.patch.object(cli.net, "HERE", Path(self.tmp.name)),
            self.assertRaisesRegex(cli.CliError, "Python modules are missing"),
        ):
            cli.integration()

    def test_receive_command(self):
        with mock.patch.object(cli.subprocess, "Popen") as popen:
            popen.return_value.stdout = io.StringIO("")
            cli.Receiver("/dev/lirc1", "/dev/lirc2")
        self.assertEqual(
            ["irlingo", "--receive", "--receiver", "/dev/lirc1", "--carrier", "/dev/lirc2"], popen.call_args.args[0]
        )


class TestServe(Environment):
    def setUp(self):
        super().setUp()
        self.stub = Path(self.tmp.name) / "irlingo"
        self.calls = Path(self.tmp.name) / "calls.txt"
        self.stub.write_text(
            f"#!{sys.executable}\n"
            "import json, sys, time\n"
            f"open({str(self.calls)!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n"
            "if sys.argv[1] == '--version':\n"
            "    print('irlingo 4.0.0')\n"
            "elif sys.argv[1] == '--receive':\n"
            f"    for code in {[nec(1), nec(2)]!r}:\n"
            "        print(json.dumps({'timings': code, 'measured_frequency': 38000}), flush=True)\n"
            "elif sys.argv[2] == '1000':\n"
            "    print('Cannot open /dev/lirc0', file=sys.stderr)\n"
            "    sys.exit(1)\n"
        )
        self.stub.chmod(0o755)
        self.enterContext(mock.patch.dict(os.environ, {"IRLINGO": str(self.stub)}))
        self.token_file = Path(self.tmp.name) / "etc" / "token"
        options = args(
            "--serve",
            "--port",
            "0",
            "--bind",
            "127.0.0.1",
            "--token-file",
            str(self.token_file),
            "--transmitter",
            "/dev/lirc1",
            "--receiver",
            "/dev/lirc2",
        )
        self.server = cli.serve(options)
        self.addCleanup(self.server.server_close)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.token = self.token_file.read_text().strip()
        self.base = f"https://127.0.0.1:{self.server.server_address[1]}"
        # the certificate is self-signed: pinned by its fingerprint, as clients do
        self.context = ssl.create_default_context()
        self.context.check_hostname = False
        self.context.verify_mode = ssl.CERT_NONE

    def request(self, path, body=None, token=None, raw=None):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        headers = {"Authorization": f"Bearer {token or self.token}"}
        request = urllib.request.Request(self.base + path, data=data, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=10, context=self.context) as response:
                return response.status, response.read().decode()
        except urllib.error.HTTPError as err:
            return err.code, err.read().decode()

    def test_token(self):
        self.assertEqual(0o600, self.token_file.stat().st_mode & 0o777)
        self.assertIn(self.token, self.out.getvalue())
        self.assertEqual(self.token, cli.serve_token(self.token_file))  # kept
        status, body = self.request("/version", token="wrong")
        self.assertEqual(401, status)
        self.assertIn("token", json.loads(body)["error"])

    def test_certificate(self):
        certificate = self.token_file.parent / "serve.crt"
        key = self.token_file.parent / "serve.key"
        self.assertEqual(0o600, key.stat().st_mode & 0o777)
        printed = cli.fingerprint(certificate)
        self.assertRegex(printed, r"^([0-9A-F]{2}:){31}[0-9A-F]{2}$")
        self.assertIn(printed, self.out.getvalue())
        with (
            socket.create_connection(("127.0.0.1", self.server.server_address[1]), timeout=10) as raw,
            self.context.wrap_socket(raw) as tls,
        ):
            served = hashlib.sha256(tls.getpeercert(binary_form=True)).hexdigest()
        self.assertEqual(printed.replace(":", "").lower(), served)
        self.assertEqual(certificate, cli.serve_certificate(self.token_file)[0])  # kept
        self.assertEqual(printed, cli.fingerprint(certificate))
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(0, cli.main(["--fingerprint", "--token-file", str(self.token_file)]))
        self.assertEqual(printed + "\n", out.getvalue())

    def test_plain_http_refused(self):
        request = urllib.request.Request(
            self.base.replace("https:", "http:") + "/version", headers={"Authorization": f"Bearer {self.token}"}
        )
        with self.assertRaises((urllib.error.URLError, ConnectionError, http.client.HTTPException)):
            urllib.request.urlopen(request, timeout=10).read()
        self.assertEqual(200, self.request("/version")[0])  # still serving

    def test_version(self):
        self.assertEqual((200, '{"version": "4.0.0"}'), self.request("/version"))
        self.assertEqual(404, self.request("/nothing")[0])
        self.assertEqual(404, self.request("/nothing", {})[0])

    def test_send(self):
        self.assertEqual(204, self.request("/send", {"frequency": 38000, "timings": [9000, -4500, 560]})[0])
        self.assertIn("--send-raw 38000 9000,-4500,560 --transmitter /dev/lirc1\n", self.calls.read_text())
        status, body = self.request("/send", {"frequency": 1000, "timings": [560]})
        self.assertEqual((500, "Cannot open /dev/lirc0"), (status, json.loads(body)["error"]))
        for wrong in (
            {"frequency": 38000},
            {"frequency": "38k", "timings": [1]},
            {"frequency": 38000, "timings": []},
            {"frequency": 38000, "timings": [1, 0]},
        ):
            self.assertEqual(400, self.request("/send", wrong)[0], wrong)
        self.assertEqual(400, self.request("/send", raw=b"{not json")[0])

    def test_receive(self):
        status, body = self.request("/receive")
        self.assertEqual(200, status)
        lines = [json.loads(line) for line in body.splitlines() if line]
        self.assertEqual([nec(1), nec(2)], [line["timings"] for line in lines])
        self.assertIn("--receive --receiver /dev/lirc2\n", self.calls.read_text())

    def test_quiet_receiver_keeps_alive(self):
        with mock.patch.object(cli, "KEEPALIVE", 0.05):
            self.stub.write_text(f"#!{sys.executable}\nimport time\ntime.sleep(0.3)\n")
            status, body = self.request("/receive")
        self.assertEqual(200, status)
        self.assertTrue(body.startswith("\n"))


if __name__ == "__main__":
    unittest.main()
