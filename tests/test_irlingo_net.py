"""Tests of irlingo_net.py, the devices on the network, and of the irlingo
command using them: a Pi through a real irlingo --serve on 127.0.0.1 (when
aiohttp is installed), an ESPHome device and zeroconf through fakes of
their libraries."""

import asyncio
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import types
import unittest
from unittest import mock

import irlingo_cli as cli
import irlingo_net as net
from test_irlingo_cli import nec

ROOT = Path(__file__).resolve().parent.parent
NEC = [9000, -4500, 560, -560, 560, -1690, 560]

try:
    import aiohttp  # noqa: F401

    HAVE_AIOHTTP = True
except ImportError:
    HAVE_AIOHTTP = False


class FakeKeyring:
    def __init__(self):
        self.secrets = {}

    def get_password(self, service, name):
        return self.secrets.get((service, name))

    def set_password(self, service, name, secret):
        self.secrets[(service, name)] = secret

    def delete_password(self, service, name):
        self.secrets.pop((service, name), None)


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.enterContext(mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.folder / "config")}))
        self.enterContext(mock.patch.object(net, "_keyring", return_value=None))
        self.out = io.StringIO()
        self.enterContext(contextlib.redirect_stdout(self.out))


class TestNaming(unittest.TestCase):
    def test_urls(self):
        self.assertEqual({"scheme": "serve", "host": "pi.local", "port": None}, net.parse_url("serve://pi.local"))
        self.assertEqual(
            {"scheme": "ssh", "host": "pi.local", "port": 2222, "user": "pi"}, net.parse_url("ssh://pi@pi.local:2222")
        )
        self.assertEqual(
            {"scheme": "esphome", "host": "blaster.local", "port": None, "entity": "ir_emitter_strong"},
            net.parse_url("esphome://blaster.local/ir_emitter_strong"),
        )
        for wrong, message in (
            ("http://pi.local", "no device"),
            ("serve://", "no device"),
            ("ssh://pi.local", "needs the user"),
            ("serve://pi.local/emitter", "only an esphome"),
            ("serve://pi.local:99999", "serve://pi.local:99999"),
        ):
            with self.subTest(wrong), self.assertRaisesRegex(net.DeviceError, message):
                net.parse_url(wrong)

    def test_config_dir(self):
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": "/x", "APPDATA": "/appdata"}):
            self.assertEqual(Path("/x/irlingo"), net.config_dir())
            del os.environ["XDG_CONFIG_HOME"]
            with mock.patch.object(net.sys, "platform", "win32"):
                self.assertEqual(Path("/appdata/irlingo"), net.config_dir())
            with mock.patch.object(net.sys, "platform", "linux"):
                self.assertEqual(Path.home() / ".config" / "irlingo", net.config_dir())

    def test_keyring_missing_or_failing(self):
        with mock.patch.dict(sys.modules, {"keyring": None}):
            self.assertIsNone(net._keyring())
        fail = types.ModuleType("keyring.backends.fail")

        class FailKeyring:
            pass

        fail.Keyring = FailKeyring
        backends = types.ModuleType("keyring.backends")
        backends.fail = fail
        keyring = types.ModuleType("keyring")
        keyring.backends = backends
        keyring.get_keyring = FailKeyring
        modules = {"keyring": keyring, "keyring.backends": backends, "keyring.backends.fail": fail}
        with mock.patch.dict(sys.modules, modules):
            self.assertIsNone(net._keyring())
            keyring.get_keyring = mock.Mock(side_effect=RuntimeError("no D-Bus"))
            self.assertIsNone(net._keyring())
            keyring.get_keyring = object
            self.assertIs(keyring, net._keyring())


class TestStore(Folder):
    def test_without_keyring(self):
        store = net.DeviceStore(self.folder, keyring_module=None)
        store._keyring = None
        self.assertEqual({}, store.load())
        where = store.put("pi", {"url": "serve://pi.local", "secret": "token"})
        self.assertIn("readable by you only", where)
        if os.name == "posix":
            self.assertEqual(0o600, store.path.stat().st_mode & 0o777)
        self.assertEqual({"url": "serve://pi.local", "secret": "token"}, store.get("pi"))
        store.update("pi", fingerprint="AA")
        store.update("other", fingerprint="BB")  # not there: nothing
        self.assertEqual("AA", store.get("pi")["fingerprint"])
        self.assertEqual("nowhere: it has none", store.put("blaster", {"url": "esphome://b.local"}))
        with self.assertRaisesRegex(net.DeviceError, "devices: blaster, pi"):
            store.get("tv")
        store.remove("pi")
        with self.assertRaisesRegex(net.DeviceError, "no device named 'pi'"):
            store.remove("pi")

    def test_with_keyring(self):
        keyring = FakeKeyring()
        store = net.DeviceStore(self.folder, keyring_module=keyring)
        self.assertEqual("the system's keyring", store.put("pi", {"url": "serve://pi.local", "secret": "token"}))
        self.assertNotIn("token", store.path.read_text())
        self.assertEqual("token", store.get("pi")["secret"])
        store.remove("pi")
        self.assertEqual({}, keyring.secrets)

    def test_keyring_refusing(self):
        keyring = mock.Mock()
        keyring.set_password.side_effect = RuntimeError("locked")
        store = net.DeviceStore(self.folder, keyring_module=keyring)
        self.assertIn("readable by you only", store.put("pi", {"url": "serve://pi.local", "secret": "token"}))
        self.assertEqual("token", store.get("pi")["secret"])

    def test_unreadable(self):
        store = net.DeviceStore(self.folder, keyring_module=None)
        store.path.write_text("{")
        with self.assertRaisesRegex(net.DeviceError, "cannot read"):
            store.load()
        store.path.write_text("[]")
        self.assertEqual({}, store.load())

    def test_open_device(self):
        store = net.DeviceStore(self.folder, keyring_module=None)
        store.put("pi", {"url": "serve://pi.local"})
        with self.assertRaisesRegex(net.DeviceError, "needs a token or key"):
            net.open_device("pi", store)
        with self.assertRaisesRegex(net.DeviceError, "needs a token or key"):
            net.open_device("ssh://pi@pi.local", store)
        loop = net.Loop()
        self.addCleanup(loop.close)
        device = net.open_device("esphome://blaster.local", store, loop)
        self.assertIsInstance(device, net.EsphomeDevice)
        self.assertIsNone(device.store)
        store.put("pi", {"url": "serve://pi.local", "secret": "t"})
        device = net.open_device("pi", store, loop)
        self.assertIsInstance(device, net.PiDevice)
        self.assertIs(store, device.store)


class TestLoop(unittest.TestCase):
    def test_timeout(self):
        loop = net.Loop()
        self.addCleanup(loop.close)
        self.assertEqual(3, loop.run(asyncio.sleep(0, 3)))
        with self.assertRaisesRegex(net.DeviceError, "no answer"):
            loop.run(asyncio.sleep(5), timeout=0.05)


class FakeDevice(net.Device):
    """A device sending the codes given, and keeping what it sends."""

    def __init__(self, codes=(), error=None, delay=0.0):
        super().__init__("fake", {"url": "serve://fake"}, None, net.Loop())
        self.delay = delay
        self.codes_given = list(codes)
        self.error = error
        self.sent = []
        self.closed = False

    async def _version(self):
        return "4.1.0"

    async def _send(self, frequency, timings):
        if self.error:
            raise net.DeviceError(self.error)
        self.sent.append((frequency, timings))

    async def codes(self):
        for code in self.codes_given:
            await asyncio.sleep(self.delay)
            yield code
        if self.error:
            raise RuntimeError(self.error)

    async def _close(self):
        self.closed = True


class TestReceiver(unittest.TestCase):
    def test_codes_then_end(self):
        device = FakeDevice([{"timings": [315, 1132574136]}, {"timings": NEC}])
        receiver = device.receiver()
        self.assertEqual({"timings": NEC}, receiver.next(0, timeout=5))
        with self.assertRaisesRegex(net.DeviceError, "stopped sending"):
            receiver.next(0, timeout=5)
        with self.assertRaisesRegex(net.DeviceError, "stopped sending"):
            receiver.next(0, timeout=5)  # stays stopped
        receiver.close()
        device.close()
        self.assertTrue(device.closed)

    def test_error_and_timeout(self):
        receiver = FakeDevice(error="connection lost").receiver()
        with self.assertRaisesRegex(net.DeviceError, "fake: connection lost"):
            receiver.next(0, timeout=5)
        receiver = FakeDevice().receiver()
        receiver._task.cancel()
        slow = FakeDevice()

        async def never():
            await asyncio.sleep(10)
            yield {}

        slow.codes = never
        quiet = slow.receiver()
        with self.assertRaisesRegex(net.DeviceError, "no code received"):
            quiet.next(0, timeout=0.05)
        quiet.close()

    def test_old_codes_skipped(self):
        device = FakeDevice([{"timings": [1]}])
        receiver = device.receiver()
        with self.assertRaises(net.DeviceError):
            receiver.next(10**9, timeout=0.5)

    def test_base_device(self):
        device = net.Device("x", {}, None, net.Loop())
        for call in (device.version, lambda: device.send(1, [1])):
            with self.assertRaises(NotImplementedError):
                call()
        with self.assertRaises(NotImplementedError):
            device.codes()
        device.close()


# --- a Pi through a real irlingo --serve


def nec_stub(folder: Path) -> Path:
    stub = folder / "irlingo"
    calls = folder / "calls.txt"
    stub.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        f"open({str(calls)!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n"
        "if sys.argv[1] == '--version':\n"
        "    print('irlingo 4.1.0')\n"
        "elif sys.argv[1] == '--receive':\n"
        f"    print(json.dumps({{'timings': {NEC!r}, 'measured_frequency': 38000}}), flush=True)\n"
    )
    stub.chmod(0o755)
    return stub


@unittest.skipUnless(HAVE_AIOHTTP and sys.platform == "linux", "needs aiohttp, OpenSSL and a script as irlingo")
class TestServeDevice(Folder):
    def setUp(self):
        super().setUp()
        stub = nec_stub(self.folder)
        self.enterContext(mock.patch.dict(os.environ, {"IRLINGO": str(stub), "IRLINGO_DATADIR": str(ROOT)}))
        options = cli.parser().parse_args(
            ["--serve", "--port", "0", "--bind", "127.0.0.1", "--token-file", str(self.folder / "etc" / "token")]
        )
        self.server = cli.serve(options)
        self.addCleanup(self.server.server_close)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.token = (self.folder / "etc" / "token").read_text().strip()
        self.url = f"serve://127.0.0.1:{self.server.server_address[1]}"
        self.calls = self.folder / "calls.txt"

    def test_add_send_receive(self):
        with mock.patch("getpass.getpass", return_value=self.token):
            self.assertEqual(0, cli.main(["--add-device", "pi", self.url]))
        printed = self.out.getvalue()
        self.assertIn("Added pi: 4.1.0", printed)
        fingerprint = cli.fingerprint(self.folder / "etc" / "serve.crt")
        self.assertIn(fingerprint, printed)
        store = net.DeviceStore()
        self.assertEqual(fingerprint, store.get("pi")["fingerprint"])  # pinned

        self.assertEqual(0, cli.main(["--device", "pi", "--send-raw", "38000", "9000,-4500,560"]))
        self.assertIn("--send-raw 38000 9000,-4500,560", self.calls.read_text())
        self.assertEqual(0, cli.main(["-d", "pi", "-r", "sony/RM-ED011", "-f", "key=KEY_POWER"]))
        self.assertIn("--send-raw 40000 2453,", self.calls.read_text())

        device = net.open_device("pi")
        receiver = device.receiver()
        self.assertEqual({"timings": NEC, "measured_frequency": 38000}, receiver.next(0, timeout=10))
        receiver.close()
        device.close()

    def test_wrong_token_and_certificate(self):
        with mock.patch("getpass.getpass", return_value="wrong"):
            self.assertEqual(1, cli.main(["--add-device", "pi", self.url]))
        store = net.DeviceStore()
        store.put("pi", {"url": self.url, "secret": self.token, "fingerprint": "00:" * 31 + "00"})
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(1, cli.main(["--device", "pi", "--send-raw", "38000", "9000"]))
        self.assertIn("not the one kept", err.getvalue())
        with mock.patch("getpass.getpass", return_value=""):
            self.assertEqual(1, cli.main(["--add-device", "pi", self.url]))


class TestPiOverSsh(Folder):
    def test_host_key_kept(self):
        pi = types.SimpleNamespace(
            CONF_HOST="host", CONF_PORT="port", CONF_USERNAME="username", CONF_PRIVATE_KEY="private_key",
            CONF_HOST_KEY="host_key", SSH_PORT=22, PiError=type("PiError", (Exception,), {}),
            received=lambda line: (json.loads(line)["timings"], None) if line.strip() else None,
        )  # fmt: skip

        class Transport:
            made = []

            def __init__(self, data):
                self.data = data
                self.host_key = data.get("host_key") or "ssh-ed25519 AAAAseen"
                Transport.made.append(self)

            async def version(self):
                return "4.1.0"

            async def send(self, frequency, timings):
                if frequency == 1:
                    raise pi.PiError("Cannot open /dev/lirc0")

            async def receive(self):
                yield "\n"
                yield json.dumps({"timings": NEC}) + "\n"
                raise pi.PiError("connection lost")

            async def close(self):
                self.closed = True

        pi.SshTransport = Transport
        store = net.DeviceStore(self.folder, keyring_module=None)
        store.put("pi", {"url": "ssh://pi@pi.local", "secret": "KEY"})
        with (
            mock.patch.object(net, "pi_modules", return_value=pi),
            mock.patch.dict(sys.modules, {"asyncssh": mock.Mock()}),
        ):
            device = net.open_device("pi", store)
            self.assertEqual("4.1.0", device.version())
            self.assertEqual(
                {"host": "pi.local", "port": 22, "username": "pi", "private_key": "KEY"}, Transport.made[0].data
            )
            self.assertEqual("ssh-ed25519 AAAAseen", store.get("pi")["host_key"])
            with self.assertRaisesRegex(net.DeviceError, "Cannot open"):
                device.send(1, NEC)
            receiver = device.receiver()
            self.assertEqual({"timings": NEC}, receiver.next(0, timeout=5))
            with self.assertRaisesRegex(net.DeviceError, "connection lost"):
                receiver.next(0, timeout=5)
            device.close()
            self.assertTrue(Transport.made[0].closed)
        with (
            mock.patch.dict(sys.modules, {"asyncssh": None}),
            mock.patch.object(net, "pi_modules", return_value=pi),
            self.assertRaisesRegex(net.DeviceError, "pip install asyncssh"),
        ):
            net.open_device("pi", store).version()

    def test_modules_missing(self):
        with (
            mock.patch.object(net, "integration_module", side_effect=ImportError(name="aiohttp")),
            self.assertRaisesRegex(net.DeviceError, "pip install aiohttp"),
        ):
            net.pi_modules()
        with mock.patch.object(net, "HERE", self.folder), mock.patch.dict(sys.modules):
            sys.modules.pop("irlingo_ha", None)
            with self.assertRaisesRegex(net.DeviceError, "modules are missing"):
                net.integration_module("record")


# --- an ESPHome device, through a fake aioesphomeapi


def fake_esphome(entities, fail=False):
    module = types.ModuleType("aioesphomeapi")

    class APIConnectionError(Exception):
        pass

    class InfraredCapability:
        TRANSMITTER = 1
        RECEIVER = 2

    class InfraredInfo:
        def __init__(self, object_id, key, capabilities, name=None):
            self.object_id, self.key, self.capabilities, self.name = object_id, key, capabilities, name or object_id
            self.device_id = 0

    class APIClient:
        made = []

        def __init__(self, host, port, password, *, noise_psk=None, client_info=""):
            self.host, self.port, self.noise_psk = host, port, noise_psk
            self.sent = []
            self.receive = None
            self.states = None
            APIClient.made.append(self)

        async def connect(self, login=False):
            if fail:
                raise APIConnectionError("refused")

        async def list_entities_services(self):
            return module.entities, []

        async def device_info(self):
            return types.SimpleNamespace(esphome_version="2026.11.0")

        def infrared_rf_transmit_raw_timings(self, key, carrier_frequency, timings, device_id=0):
            self.sent.append((key, carrier_frequency, timings))

        def subscribe_infrared_rf_receive(self, callback):
            self.receive = callback
            return lambda: None

        def subscribe_states(self, callback):
            self.states = callback

        async def disconnect(self):
            self.disconnected = True

    module.APIClient, module.APIConnectionError = APIClient, APIConnectionError
    module.InfraredCapability, module.InfraredInfo = InfraredCapability, InfraredInfo
    module.entities = [entity(module) for entity in entities]
    return module


def emitter(module, object_id="ir_emitter", key=1):
    return module.InfraredInfo(object_id, key, module.InfraredCapability.TRANSMITTER)


def sensor(object_id, key):
    return lambda module: types.SimpleNamespace(object_id=object_id, key=key)


class TestEsphome(Folder):
    def device(self, module, url="esphome://blaster.local", secret="PSK"):
        self.enterContext(mock.patch.dict(sys.modules, {"aioesphomeapi": module}))
        settings = {"url": url}
        if secret:
            settings["secret"] = secret
        device = net.EsphomeDevice("blaster", settings, None, net.Loop())
        self.addCleanup(device.close)
        return device

    def test_send_and_receive(self):
        module = fake_esphome(
            [
                lambda m: emitter(m),
                lambda m: emitter(m, "ir_emitter_strong", 2),
                lambda m: m.InfraredInfo("ir_receiver", 3, m.InfraredCapability.RECEIVER),
                sensor("ir_carrier_frequency", 10),
                sensor("ir_carrier_duty_cycle", 11),
            ]
        )
        device = self.device(module)
        self.assertEqual("ESPHome 2026.11.0", device.version())
        client = module.APIClient.made[0]
        self.assertEqual(("blaster.local", 6053, "PSK"), (client.host, client.port, client.noise_psk))
        device.send(38000, NEC)
        self.assertEqual([(1, 38000, NEC)], client.sent)
        self.assertEqual(
            [("ir_emitter", "emitter"), ("ir_emitter_strong", "emitter"), ("ir_receiver", "receiver")],
            device.entities(),
        )
        receiver = device.receiver()
        for _ in range(100):
            if client.receive is not None:
                break
            threading.Event().wait(0.01)
        loop = device.loop.loop
        state = types.SimpleNamespace
        loop.call_soon_threadsafe(client.states, state(key=10, state=37950.0, missing_state=False))
        loop.call_soon_threadsafe(client.states, state(key=11, state=33.0, missing_state=False))
        loop.call_soon_threadsafe(client.states, state(key=99, state=1.0, missing_state=False))
        loop.call_soon_threadsafe(client.receive, types.SimpleNamespace(key=7, device_id=0, timings=[1]))
        loop.call_soon_threadsafe(client.receive, types.SimpleNamespace(key=3, device_id=0, timings=NEC))
        self.assertEqual(
            {"timings": NEC, "measured_frequency": 37950.0, "measured_dutycycle": 0.33}, receiver.next(0, timeout=5)
        )
        receiver.close()

    def test_entity_chosen(self):
        module = fake_esphome([lambda m: emitter(m), lambda m: emitter(m, "ir_emitter_strong", 2)])
        device = self.device(module, "esphome://blaster.local/ir_emitter_strong")
        device.send(38000, NEC)
        self.assertEqual(2, module.APIClient.made[0].sent[0][0])

    def test_missing_entities(self):
        module = fake_esphome([lambda m: emitter(m)])
        with self.assertRaisesRegex(net.DeviceError, "no infrared emitter named 'other'.*ir_emitter"):
            self.device(module, "esphome://b.local/other").send(38000, NEC)
        module = fake_esphome([])
        with self.assertRaisesRegex(net.DeviceError, "has no infrared emitter"):
            self.device(module, secret=None).send(38000, NEC)
        self.assertIsNone(module.APIClient.made[0].noise_psk)

    def test_unreachable(self):
        with self.assertRaisesRegex(net.DeviceError, "cannot connect to the ESPHome device b.local: refused"):
            self.device(fake_esphome([], fail=True), "esphome://b.local").version()
        with mock.patch.dict(sys.modules, {"aioesphomeapi": None}):
            device = net.EsphomeDevice("x", {"url": "esphome://b.local"}, None, net.Loop())
            with self.assertRaisesRegex(net.DeviceError, "pip install aioesphomeapi"):
                device.version()


# --- finding devices


class TestDiscover(Folder):
    def test_found(self):
        zeroconf = types.ModuleType("zeroconf")
        infos = {
            "irlingo on pi._irlingo._tcp.local.": types.SimpleNamespace(server="pi.local.", port=8237),
            "blaster._esphomelib._tcp.local.": types.SimpleNamespace(server="blaster.local.", port=6053),
            "odd._esphomelib._tcp.local.": types.SimpleNamespace(server="odd.local.", port=7000),
            "gone._esphomelib._tcp.local.": None,
        }

        class Zeroconf:
            def get_service_info(self, kind, name, timeout=0):
                return infos[name]

            def close(self):
                pass

        class ServiceBrowser:
            def __init__(self, zc, kind, listener):
                for name in infos:
                    if name.endswith(kind):
                        listener.add_service(zc, kind, name)
                listener.update_service(zc, kind, "")
                listener.remove_service(zc, kind, "")

            def cancel(self):
                pass

        zeroconf.Zeroconf, zeroconf.ServiceBrowser = Zeroconf, ServiceBrowser
        with mock.patch.dict(sys.modules, {"zeroconf": zeroconf}), mock.patch.object(net.time, "sleep"):
            self.assertEqual(
                [
                    ("blaster", "esphome://blaster.local", "ESPHome device"),
                    ("odd", "esphome://odd.local:7000", "ESPHome device"),
                    ("irlingo on pi", "serve://pi.local", "irlingo --serve on a Raspberry Pi"),
                ],
                net.discover(),
            )
            self.assertEqual(0, cli.main(["--discover"]))
            self.assertIn("serve://pi.local  irlingo on pi, irlingo --serve on a Raspberry Pi", self.out.getvalue())
            infos.clear()
            self.assertEqual(0, cli.main(["--discover"]))
            self.assertIn("None found", self.out.getvalue())
        with mock.patch.dict(sys.modules, {"zeroconf": None}), contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(1, cli.main(["--discover"]))
        self.assertIn("pip install zeroconf", err.getvalue())


# --- the command


class TestCommand(Folder):
    def setUp(self):
        super().setUp()
        self.device = FakeDevice([{"timings": NEC, "measured_frequency": 38000}])
        self.enterContext(mock.patch.object(net, "open_device", return_value=self.device))
        self.enterContext(mock.patch.dict(os.environ, {"IRLINGO_DATADIR": str(ROOT)}))
        self.err = io.StringIO()
        self.enterContext(contextlib.redirect_stderr(self.err))

    def test_send_remote_and_raw(self):
        self.assertEqual(0, cli.main(["-d", "x", "--remote", "sony/RM-ED011", "--feature", "key=KEY_POWER"]))
        frequency, timings = self.device.sent[0]
        self.assertEqual(40000, frequency)
        self.assertEqual(2453, timings[0])
        self.assertEqual(0, cli.main(["-d", "x", "--send-raw", "38000", "9000,-4500,560"]))
        self.assertEqual((38000, [9000, -4500, 560]), self.device.sent[1])
        for wrong, message in (
            (["--send-raw", "38k", "9000"], "FREQUENCY"),
            (["--send-raw", "38000", "9000,x"], "DURATIONS"),
            (["--send-raw", "38000", "0"], "above 0"),
            (["-r", "sony/RM-ED011", "-f", "key"], "NAME=VALUE"),
            (["-r", "sony/RM-ED011", "-f", "key=NOPE"], "sony/RM-ED011"),
            (["-r", "sony/NOPE"], "no remote sony/NOPE"),
        ):
            with self.subTest(wrong):
                self.assertEqual(1, cli.main(["-d", "x", *wrong]))
                self.assertIn(message, self.err.getvalue())
        self.device.error = "Cannot open /dev/lirc0"
        self.assertEqual(1, cli.main(["-d", "x", "--send-raw", "38000", "9000"]))
        self.assertEqual(1, cli.main(["-d", "x", "-r", "sony/RM-ED011", "-f", "key=KEY_POWER"]))
        self.assertIn("Cannot open", self.err.getvalue())

    def test_receive(self):
        self.device.delay = 0.3
        self.assertEqual(1, cli.main(["-d", "x", "--receive", "--timeout", "0.1"]))
        self.assertIn(json.dumps({"timings": NEC, "measured_frequency": 38000}), self.out.getvalue())
        self.assertIn("stopped sending", self.err.getvalue())

    def test_identify_through_device(self):
        remote = cli.load_remote("sony/RM-ED011")
        code = {"timings": remote.timings(remote.encode({"key": "KEY_POWER"}))}
        repeat = {"timings": [9000, -2250, 560, -40000]}
        self.device = FakeDevice([code, repeat], delay=0.3)
        net.open_device.return_value = self.device
        self.assertEqual(0, cli.main(["-d", "x", "--identify", "--timeout", "2"]), self.err.getvalue())
        self.assertIn("sent every key so far", self.out.getvalue())
        self.assertNotIn("No remote sends this code", self.out.getvalue())  # the repeat code

    def test_record_through_device(self):
        device = FakeDevice([{"timings": nec(1)}] * 2, delay=0.3)
        with (
            mock.patch.object(net, "open_device", return_value=device),
            mock.patch.object(cli.sys.stdin, "isatty", return_value=True),
            mock.patch("builtins.input", return_value="y"),
        ):
            self.assertEqual(0, cli.main(["-d", "x", "--record", "acme/tv", "-f", "key=POWER"]), self.err.getvalue())
        self.assertIn("recorded through x", (cli.user_remotes() / "acme" / "tv.jsonl").read_text())
        self.assertTrue(device.sent)  # the key tried
        self.assertIn("Sent.", self.out.getvalue())

    def test_remotes(self):
        self.assertEqual(0, cli.main(["--list"]))
        self.assertIn("sony/RM-ED011\n", self.out.getvalue())
        self.assertEqual(0, cli.main(["--remote", "RM-ED011", "--help"]))
        self.assertIn("KEY_POWER", self.out.getvalue())
        self.assertEqual(ROOT / "conf/remotes/sony/RM-ED011.json", cli.find_remote("RM-ED011"))
        own = self.folder / "own.json"
        own.write_text((ROOT / "conf/remotes/sony/RM-ED011.json").read_text())
        self.assertEqual(own, cli.find_remote(str(own)))
        with (
            mock.patch.object(Path, "glob", return_value=[Path("a/x.json"), Path("b/x.json")]),
            self.assertRaisesRegex(cli.CliError, "several remotes.*a/x, b/x"),
        ):
            cli.find_remote("x")
        with self.assertRaisesRegex(cli.CliError, "no remote nothing_like_it"):
            cli.find_remote("nothing_like_it")
        broken = self.folder / "broken.json"
        broken.write_text("{")
        with self.assertRaisesRegex(cli.CliError, "cannot read"):
            cli.load_remote(str(broken))

    def test_windows_folders(self):
        self.assertEqual("aux_", cli.folder("aux", windows=True))
        self.assertEqual("AUX_", cli.folder("AUX", windows=True))
        self.assertEqual("aux", cli.folder("aux", windows=False))
        self.assertEqual("sony", cli.folder("sony", windows=True))
        self.assertEqual("aux", cli.manufacturer_of("aux_"))
        self.assertEqual("sony_", cli.manufacturer_of("sony_"))
        self.assertEqual("aux/hvac_aux", cli.shown("aux_/hvac_aux"))
        self.assertEqual("hvac_aux", cli.shown("hvac_aux"))
        packaged = self.folder / "data" / "conf" / "remotes" / "aux_"
        packaged.mkdir(parents=True)
        # Windows has no conf/remotes/aux/ (CI leaves it out): any remote does
        (packaged / "hvac_aux.json").write_text((ROOT / "conf/remotes/sony/RM-ED011.json").read_text())
        with mock.patch.dict(os.environ, {"IRLINGO_DATADIR": str(self.folder / "data")}):
            self.assertEqual(packaged / "hvac_aux.json", cli.find_remote("aux/hvac_aux"))
            self.assertEqual(packaged / "hvac_aux.json", cli.find_remote("hvac_aux"))
            self.assertEqual(0, cli.main(["--list"]))
        self.assertIn("aux/hvac_aux\n", self.out.getvalue())

    def test_devices(self):
        store = net.DeviceStore()
        self.assertEqual(0, cli.main(["--devices"]))
        self.assertIn("No devices yet", self.out.getvalue())
        store.put("pi", {"url": "serve://pi.local", "secret": "t"})
        self.assertEqual(0, cli.main(["--devices"]))
        self.assertIn("pi  serve://pi.local\n", self.out.getvalue())
        self.assertNotIn("t\n", self.out.getvalue())
        self.assertEqual(0, cli.main(["--remove-device", "pi"]))
        self.assertEqual(1, cli.main(["--remove-device", "pi"]))
        store.path.write_text("{")
        self.assertEqual(1, cli.main(["--devices"]))

    def test_add_devices(self):
        pi = mock.Mock()
        pi.ssh_key.return_value = ("PRIVATE", 'command="irlingo --ssh" KEY irlingo-cli')
        real = net.integration_module

        def modules(name):
            return pi if name == "raspberry_pi" else real(name)

        class Esphome(FakeDevice):
            def entities(self):
                return [("ir_emitter", "emitter")]

        made = []

        def device(cls):
            esphome = cls is net.EsphomeDevice

            def make(name, settings, store, loop):
                found = (Esphome if esphome else FakeDevice)()
                found.name, found.settings = name, dict(settings, host_key="ssh-ed25519 K")
                made.append(found)
                return found

            return make

        with (
            mock.patch.object(net, "integration_module", side_effect=modules),
            mock.patch.object(net, "PiDevice", side_effect=device(net.PiDevice)),
            mock.patch.object(net, "EsphomeDevice", side_effect=device(net.EsphomeDevice)),
            mock.patch("builtins.input", return_value=""),
            mock.patch("getpass.getpass", return_value=""),
        ):
            self.assertEqual(0, cli.main(["--add-device", "pi", "ssh://pi@pi.local"]))
            self.assertIn('command="irlingo --ssh" KEY irlingo-cli', self.out.getvalue())
            self.assertIn("SSH host key", self.out.getvalue())
            self.assertEqual("PRIVATE", net.DeviceStore().get("pi")["secret"])
            pi.ssh_key.assert_called_with("irlingo-cli")
            self.assertEqual(1, cli.main(["--add-device", "blaster", "esphome://b.local"]))
            self.assertIn("--insecure", self.err.getvalue())
            self.assertEqual(0, cli.main(["--add-device", "blaster", "esphome://b.local", "--insecure"]))
            self.assertIn("ir_emitter (emitter)", self.out.getvalue())
            for wrong in (["bad name", "serve://x"], ["x", "http://x"]):
                self.assertEqual(1, cli.main(["--add-device", *wrong]))
            pi.ssh_key.side_effect = ImportError
            self.assertEqual(1, cli.main(["--add-device", "pi2", "ssh://pi@pi.local"]))
            self.assertIn("pip install asyncssh", self.err.getvalue())

    def test_local_and_help(self):
        with mock.patch.object(cli, "local_program", return_value=None):
            self.assertEqual(1, cli.main(["--send-raw", "38000", "9000"]))
        self.assertIn("give --device", self.err.getvalue())
        with (
            mock.patch.object(cli, "local_program", return_value="/usr/bin/irlingo"),
            mock.patch.object(cli.subprocess, "run", return_value=types.SimpleNamespace(returncode=0)) as run,
        ):
            self.assertEqual(0, cli.main(["--receive"]))
        self.assertEqual(["/usr/bin/irlingo", "--receive"], run.call_args.args[0])
        self.assertEqual(0, cli.main(["--help"]))
        self.assertIn("--device", self.out.getvalue())
        self.assertEqual(2, cli.main([]))

    def test_local_program(self):
        program = self.folder / "irlingo"
        program.write_bytes(b"\x7fELF...")
        program.chmod(0o755)
        script = self.folder / "script"
        script.write_text("#!/bin/sh\n")
        script.chmod(0o755)
        with mock.patch.dict(os.environ, {"IRLINGO": str(program)}):
            self.assertEqual(str(program), cli.local_program())
        with mock.patch.dict(os.environ, {"IRLINGO": str(script)}):
            self.assertIsNone(cli.local_program())

    def test_version(self):
        from importlib import metadata

        with mock.patch.object(metadata, "version", return_value="4.1.0"):
            self.assertEqual(0, cli.main(["--version"]))
        self.assertIn("irlingo 4.1.0", self.out.getvalue())
        with (
            mock.patch.object(metadata, "version", side_effect=metadata.PackageNotFoundError),
            mock.patch.object(
                cli.subprocess, "run", return_value=types.SimpleNamespace(returncode=0, stdout="irlingo 4.0.4\n")
            ),
        ):
            self.assertEqual("4.0.4", cli.version())
        with (
            mock.patch.object(metadata, "version", side_effect=metadata.PackageNotFoundError),
            mock.patch.object(cli.subprocess, "run", side_effect=OSError),
        ):
            self.assertEqual("unknown", cli.version())

    def test_output_closed(self):
        """irlingo --list | head: the reader stops, as a broken pipe, or on
        Windows as EINVAL; another EINVAL is an error."""
        import errno

        class Closed(io.StringIO):
            def flush(self):
                raise OSError(errno.EINVAL, "Invalid argument")

        for error, out in (
            (BrokenPipeError(), io.StringIO()),
            (OSError(errno.EINVAL, "Invalid argument"), Closed()),
        ):
            with (
                mock.patch.object(cli, "main", side_effect=error),
                mock.patch.object(cli.sys, "stdout", out),
                mock.patch.object(out, "fileno", return_value=1, create=True),
                mock.patch.object(cli.os, "open", return_value=99),
                mock.patch.object(cli.os, "dup2") as dup2,
                self.assertRaises(SystemExit) as stop,
            ):
                cli.run()
            self.assertEqual(1, stop.exception.code)
            dup2.assert_called_once_with(99, 1)
        with (
            mock.patch.object(cli, "main", side_effect=OSError(errno.EINVAL, "Invalid argument")),
            mock.patch.object(cli.sys, "stdout", io.StringIO()),
            self.assertRaises(OSError),
        ):
            cli.run()
        with (
            mock.patch.object(cli, "main", side_effect=PermissionError(errno.EACCES, "denied")),
            self.assertRaises(PermissionError),
        ):
            cli.run()


if __name__ == "__main__":
    unittest.main()
