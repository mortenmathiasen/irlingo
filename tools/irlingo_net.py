"""irlingo's emitters and receivers on other devices, for the irlingo command
on any computer: a Raspberry Pi with irlingo, through `irlingo --serve`
(HTTPS) or SSH, and an ESPHome device with an infrared emitter or receiver,
through ESPHome's native API.

A device is named once with `irlingo --add-device NAME URL`, which asks for
its token or key, never taken from the command line, and keeps what the first
connection showed: the Pi's certificate or SSH host key. The device is then
`--device NAME`:

  serve://irlingo-pi4.local          irlingo --serve on a Pi (port 8237)
  ssh://pi@irlingo-pi4.local         irlingo over SSH, with a key of its own
  esphome://ir-blaster.local         an ESPHome device (port 6053)
  esphome://ir-blaster.local/ir_emitter_strong
                                     ...with its emitter or receiver chosen

The transports to a Pi are those of the Home Assistant integration
(raspberry_pi.py), so the command and Home Assistant talk to a Pi alike. The
network libraries are imported only when a device needs them.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
import contextlib
import importlib
import json
import os
from pathlib import Path
import queue
import sys
import threading
import time
import types
from typing import Any
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
SCHEMES = ("serve", "ssh", "esphome")
ESPHOME_PORT = 6053
# Seconds to connect, or to wait for an answer
TIMEOUT = 15
# Seconds a carrier measured by an ESPHome device belongs to the code received
CARRIER_AGE = 2.0
# Names of the carrier sensors of irlingo's ESP32 firmware
CARRIER_SENSORS = {"ir_carrier_frequency": "measured_frequency", "ir_carrier_duty_cycle": "measured_dutycycle"}
# Microseconds no mark or space of a code lasts: longer, it is a receiver's
# glitch, e.g. the first reading of an ESPHome receiver after connecting
MAX_DURATION = 1_000_000
# keyring's service name for the secrets of the devices
KEYRING_SERVICE = "irlingo"


class DeviceError(Exception):
    """A device cannot be named, reached or used."""


class Silence(DeviceError):
    """No code was received in the time given."""


def config_dir() -> Path:
    """Where irlingo keeps its settings and recorded remotes:
    $XDG_CONFIG_HOME/irlingo when set, else %APPDATA%\\irlingo on Windows and
    ~/.config/irlingo elsewhere."""
    if os.environ.get("XDG_CONFIG_HOME"):
        return Path(os.environ["XDG_CONFIG_HOME"]) / "irlingo"
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / "irlingo"
    return Path.home() / ".config" / "irlingo"


def integration_module(name: str) -> types.ModuleType:
    """A module of the Home Assistant integration that needs no Home
    Assistant (record, identify, share, encoder, raspberry_pi): installed
    next to this file in irlingo_ha/, or in a checkout in
    custom_components/irlingo/. They are loaded as a package of their own,
    without its __init__.py, which needs Home Assistant."""
    for directory in (HERE / "irlingo_ha", HERE.parent / "custom_components" / "irlingo"):
        if (directory / "record.py").is_file():
            break
    else:
        raise DeviceError(f"irlingo's Python modules are missing from {HERE / 'irlingo_ha'}")
    if "irlingo_ha" not in sys.modules:
        package = types.ModuleType("irlingo_ha")
        package.__path__ = [str(directory)]
        sys.modules["irlingo_ha"] = package
    return importlib.import_module(f"irlingo_ha.{name}")


def missing(package: str) -> DeviceError:
    return DeviceError(f"this needs the Python package {package}: pip install {package}, or pipx install irlingo")


# --- naming devices


def parse_url(url: str) -> dict[str, Any]:
    """The parts of a device's URL: scheme, host, port, user, entity."""
    parts = urlsplit(url)
    if parts.scheme not in SCHEMES or not parts.hostname:
        raise DeviceError(f"'{url}' is no device: give serve://HOST, ssh://USER@HOST or esphome://HOST")
    try:
        port = parts.port
    except ValueError as err:
        raise DeviceError(f"'{url}': {err}") from None
    found: dict[str, Any] = {"scheme": parts.scheme, "host": parts.hostname, "port": port}
    if parts.scheme == "ssh":
        if not parts.username:
            raise DeviceError(f"'{url}' needs the user on the Pi: ssh://USER@HOST")
        found["user"] = parts.username
    entity = parts.path.strip("/")
    if entity:
        if parts.scheme != "esphome":
            raise DeviceError(f"'{url}': only an esphome:// device takes an emitter or receiver name")
        found["entity"] = entity
    return found


class DeviceStore:
    """The devices named with --add-device: devices.json in the config
    folder, and their secrets in the system's keyring (macOS Keychain,
    Windows Credential Manager, the Secret Service on Linux) when there is
    one, else in devices.json, which only the user can read."""

    def __init__(self, folder: Path | None = None, keyring_module: Any = None) -> None:
        self.path = (folder or config_dir()) / "devices.json"
        self._keyring = keyring_module if keyring_module is not None else _keyring()

    def load(self) -> dict[str, dict[str, Any]]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as err:
            raise DeviceError(f"cannot read {self.path}: {err}") from err
        return data if isinstance(data, dict) else {}

    def _save(self, devices: dict[str, dict[str, Any]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        new = self.path.with_suffix(".tmp")
        descriptor = os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            json.dump(devices, file, indent=2)
            file.write("\n")
        os.replace(new, self.path)

    def get(self, name: str) -> dict[str, Any]:
        """A device's settings, its secret included."""
        devices = self.load()
        if name not in devices:
            known = ", ".join(sorted(devices)) or "none yet"
            raise DeviceError(f"no device named '{name}' (devices: {known}); add it with --add-device {name} URL")
        device = dict(devices[name])
        if "secret" not in device and self._keyring is not None:
            with contextlib.suppress(Exception):
                secret = self._keyring.get_password(KEYRING_SERVICE, name)
                if secret is not None:
                    device["secret"] = secret
        return device

    def put(self, name: str, device: dict[str, Any]) -> str:
        """Keep a device; returns where its secret went."""
        devices = self.load()
        entry = {key: value for key, value in device.items() if key != "secret"}
        where = "nowhere: it has none"
        secret = device.get("secret")
        if secret:
            stored = False
            if self._keyring is not None:
                with contextlib.suppress(Exception):
                    self._keyring.set_password(KEYRING_SERVICE, name, secret)
                    stored = True
            if stored:
                where = "the system's keyring"
            else:
                entry["secret"] = secret
                where = f"{self.path}, readable by you only"
        devices[name] = entry
        self._save(devices)
        return where

    def update(self, name: str, **values: Any) -> None:
        """Keep what a connection showed, e.g. the Pi's certificate."""
        devices = self.load()
        if name in devices:
            devices[name].update(values)
            self._save(devices)

    def remove(self, name: str) -> None:
        devices = self.load()
        if name not in devices:
            raise DeviceError(f"no device named '{name}'")
        del devices[name]
        self._save(devices)
        if self._keyring is not None:
            with contextlib.suppress(Exception):
                self._keyring.delete_password(KEYRING_SERVICE, name)


def _keyring() -> Any:
    """The keyring module when it has a usable backend, else None."""
    try:
        import keyring  # noqa: PLC0415
        from keyring.backends import fail  # noqa: PLC0415
    except ImportError:
        return None
    try:
        backend = keyring.get_keyring()
    except Exception:  # noqa: BLE001 - any trouble: no keyring
        return None
    if isinstance(backend, fail.Keyring) or "chainer" in type(backend).__module__ and not backend.backends:
        return None
    return keyring


# --- running the network libraries in the background


class Loop:
    """An asyncio loop in a thread of its own, for the command's synchronous
    code: run() waits for a coroutine, start() lets one run."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self._thread.start()

    def run(self, coroutine: Coroutine[Any, Any, Any], timeout: float | None = None) -> Any:
        future = asyncio.run_coroutine_threadsafe(coroutine, self.loop)
        try:
            return future.result(timeout)
        except TimeoutError:
            future.cancel()
            raise DeviceError("no answer from the device") from None

    def start(self, coroutine: Coroutine[Any, Any, Any]) -> Any:
        return asyncio.run_coroutine_threadsafe(coroutine, self.loop)

    def close(self) -> None:
        self.loop.call_soon_threadsafe(self.loop.stop)
        self._thread.join(timeout=5)


class NetworkReceiver:
    """The codes a device receives, as the command's Receiver gives them
    (next() and close()): dicts with timings, and the carrier if measured."""

    def __init__(self, device: Device) -> None:
        self._device = device
        self._codes: queue.Queue[tuple[float, dict[str, Any] | None, str | None]] = queue.Queue()
        self._task = device.loop.start(self._listen())

    async def _listen(self) -> None:
        try:
            async for code in self._device.codes():
                if any(abs(duration) > MAX_DURATION for duration in code["timings"]):
                    continue
                self._codes.put((time.monotonic(), code, None))
            self._codes.put((time.monotonic(), None, "the device stopped sending codes"))
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001 - told to the user
            self._codes.put((time.monotonic(), None, str(err)))

    def next(self, since: float, timeout: float = 60) -> dict[str, Any]:
        deadline = time.monotonic() + timeout
        while True:
            try:
                received, code, error = self._codes.get(timeout=max(0.0, deadline - time.monotonic()))
            except queue.Empty:
                raise Silence(f"no code received in {timeout:.0f} seconds") from None
            if code is None:
                self._codes.put((received, None, error))
                raise DeviceError(f"receiving from {self._device.name}: {error}")
            if received >= since:
                return code

    def close(self) -> None:
        self._task.cancel()


# --- the devices


class Device:
    """An emitter and receiver on the network: version(), send() and a
    NetworkReceiver; close() when done."""

    def __init__(self, name: str, settings: dict[str, Any], store: DeviceStore | None, loop: Loop) -> None:
        self.name = name
        self.settings = settings
        self.store = store
        self.loop = loop

    def version(self) -> str:
        return self.loop.run(self._version(), TIMEOUT * 2)

    def send(self, frequency: int, timings: list[int]) -> None:
        self.loop.run(self._send(int(frequency), [int(t) for t in timings]), TIMEOUT * 2)

    def receiver(self) -> NetworkReceiver:
        return NetworkReceiver(self)

    def close(self) -> None:
        with contextlib.suppress(Exception):
            self.loop.run(self._close(), TIMEOUT)

    def keep(self, **values: Any) -> None:
        """Keep what the first connection showed, for the next ones."""
        new = {key: value for key, value in values.items() if value and self.settings.get(key) != value}
        if new:
            self.settings.update(new)
            if self.store is not None:
                self.store.update(self.name, **new)

    async def _version(self) -> str:
        raise NotImplementedError

    async def _send(self, frequency: int, timings: list[int]) -> None:
        raise NotImplementedError

    def codes(self) -> Any:
        """An async iterator of the codes received."""
        raise NotImplementedError

    async def _close(self) -> None:
        pass


def pi_modules() -> types.ModuleType:
    """The Home Assistant integration's raspberry_pi module."""
    try:
        return integration_module("raspberry_pi")
    except ImportError as err:
        raise missing(err.name or "aiohttp") from None


class PiDevice(Device):
    """A Raspberry Pi with irlingo, through irlingo --serve or SSH."""

    def __init__(self, name: str, settings: dict[str, Any], store: DeviceStore | None, loop: Loop) -> None:
        super().__init__(name, settings, store, loop)
        self._pi: Any = None
        self._transport: Any = None
        self._session: Any = None

    async def _connect(self) -> Any:
        if self._transport is not None:
            return self._transport
        pi = self._pi = self._pi or pi_modules()
        url = parse_url(self.settings["url"])
        if url["scheme"] == "serve":
            try:
                import aiohttp  # noqa: PLC0415
            except ImportError:
                raise missing("aiohttp") from None
            data = {
                pi.CONF_HOST: url["host"],
                pi.CONF_PORT: url["port"] or pi.SERVE_PORT,
                pi.CONF_TOKEN: self.settings.get("secret", ""),
            }
            if self.settings.get("fingerprint"):
                data[pi.CONF_FINGERPRINT] = self.settings["fingerprint"]
            # the system's resolver, which knows .local names
            connector = aiohttp.TCPConnector(resolver=aiohttp.ThreadedResolver())
            self._session = aiohttp.ClientSession(connector=connector)
            self._transport = pi.ServeTransport(data, self._session)
        else:
            try:
                import asyncssh  # noqa: PLC0415, F401
            except ImportError:
                raise missing("asyncssh") from None
            data = {
                pi.CONF_HOST: url["host"],
                pi.CONF_PORT: url["port"] or pi.SSH_PORT,
                pi.CONF_USERNAME: url["user"],
                pi.CONF_PRIVATE_KEY: self.settings.get("secret", ""),
            }
            if self.settings.get("host_key"):
                data[pi.CONF_HOST_KEY] = self.settings["host_key"]
            self._transport = pi.SshTransport(data)
        return self._transport

    def _kept(self) -> None:
        transport = self._transport
        self.keep(
            fingerprint=getattr(transport, "fingerprint", None),
            host_key=getattr(transport, "host_key", None),
        )

    async def _call(self, call: Callable[[Any], Coroutine[Any, Any, Any]]) -> Any:
        transport = await self._connect()
        try:
            result = await call(transport)
        except self._pi.PiError as err:
            raise DeviceError(str(err)) from err
        self._kept()
        return result

    async def _version(self) -> str:
        return await self._call(lambda transport: transport.version())

    async def _send(self, frequency: int, timings: list[int]) -> None:
        await self._call(lambda transport: transport.send(frequency, timings))

    async def codes(self) -> Any:
        transport = await self._connect()
        try:
            async for line in transport.receive():
                self._kept()
                code = self._pi.received(line)
                if code is None:
                    continue  # a keep-alive
                timings, frequency = code
                found: dict[str, Any] = {"timings": timings}
                if frequency is not None:
                    found["measured_frequency"] = frequency
                yield found
        except self._pi.PiError as err:
            raise DeviceError(str(err)) from err

    async def _close(self) -> None:
        if self._transport is not None:
            await self._transport.close()
        if self._session is not None:
            await self._session.close()


class EsphomeDevice(Device):
    """An ESPHome device with an infrared emitter or receiver, through
    ESPHome's native API, encrypted with the device's key."""

    def __init__(self, name: str, settings: dict[str, Any], store: DeviceStore | None, loop: Loop) -> None:
        super().__init__(name, settings, store, loop)
        self._client: Any = None
        self._entities: list[Any] = []
        self._carrier: dict[str, tuple[float, float]] = {}  # measured: (value, when)

    async def _connect(self) -> Any:
        if self._client is not None:
            return self._client
        try:
            from aioesphomeapi import APIClient, APIConnectionError  # noqa: PLC0415
        except ImportError:
            raise missing("aioesphomeapi") from None
        url = parse_url(self.settings["url"])
        client = APIClient(
            url["host"],
            url["port"] or ESPHOME_PORT,
            None,
            noise_psk=self.settings.get("secret") or None,
            client_info="irlingo",
        )
        try:
            async with asyncio.timeout(TIMEOUT):
                await client.connect(login=True)
                self._entities, _ = await client.list_entities_services()
        except (APIConnectionError, OSError, TimeoutError) as err:
            raise DeviceError(f"cannot connect to the ESPHome device {url['host']}: {err}") from err
        self._client = client
        sensors = {
            entity.key: CARRIER_SENSORS[entity.object_id]
            for entity in self._entities
            if getattr(entity, "object_id", None) in CARRIER_SENSORS
        }
        if sensors:

            def measured(state: Any) -> None:
                field = sensors.get(getattr(state, "key", None))
                value = getattr(state, "state", None)
                if field and isinstance(value, (int, float)) and not getattr(state, "missing_state", False):
                    self._carrier[field] = (float(value), time.monotonic())

            client.subscribe_states(measured)
        return client

    def _infrared(self, capability: str) -> Any:
        """The device's emitter or receiver: the one the URL names, else the
        first."""
        from aioesphomeapi import InfraredCapability, InfraredInfo  # noqa: PLC0415

        flag = getattr(InfraredCapability, capability)
        found = [e for e in self._entities if isinstance(e, InfraredInfo) and e.capabilities & flag]
        what = "emitter" if capability == "TRANSMITTER" else "receiver"
        wanted = parse_url(self.settings["url"]).get("entity")
        if wanted:
            chosen = [e for e in found if wanted in (e.object_id, e.name)]
            if not chosen:
                names = ", ".join(e.object_id for e in found) or "none"
                raise DeviceError(f"{self.name} has no infrared {what} named '{wanted}' (its {what}s: {names})")
            return chosen[0]
        if not found:
            raise DeviceError(f"{self.name} has no infrared {what}")
        return found[0]

    def entities(self) -> list[tuple[str, str]]:
        """The device's infrared emitters and receivers: (object_id, what)."""
        from aioesphomeapi import InfraredCapability, InfraredInfo  # noqa: PLC0415

        self.loop.run(self._connect(), TIMEOUT * 2)
        found = []
        for entity in self._entities:
            if isinstance(entity, InfraredInfo):
                kinds = [
                    kind
                    for kind, flag in (
                        ("emitter", InfraredCapability.TRANSMITTER),
                        ("receiver", InfraredCapability.RECEIVER),
                    )
                    if entity.capabilities & flag
                ]
                found.append((entity.object_id, " and ".join(kinds)))
        return found

    async def _version(self) -> str:
        client = await self._connect()
        info = await client.device_info()
        return f"ESPHome {info.esphome_version}"

    async def _send(self, frequency: int, timings: list[int]) -> None:
        client = await self._connect()
        emitter = self._infrared("TRANSMITTER")
        client.infrared_rf_transmit_raw_timings(
            emitter.key, carrier_frequency=frequency, timings=timings, device_id=emitter.device_id
        )

    async def codes(self) -> Any:
        client = await self._connect()
        receiver = self._infrared("RECEIVER")
        received: asyncio.Queue[list[int]] = asyncio.Queue()

        def got(event: Any) -> None:
            if event.key == receiver.key and event.device_id == receiver.device_id:
                received.put_nowait(list(event.timings))

        unsubscribe = client.subscribe_infrared_rf_receive(got)
        try:
            while True:
                timings = await received.get()
                # the carrier sensors report just after the code
                await asyncio.sleep(0.3)
                code: dict[str, Any] = {"timings": timings}
                for field, (value, when) in self._carrier.items():
                    if time.monotonic() - when <= CARRIER_AGE:
                        code[field] = value / 100 if field == "measured_dutycycle" else value
                yield code
        finally:
            unsubscribe()

    async def _close(self) -> None:
        if self._client is not None:
            with contextlib.suppress(Exception):
                await self._client.disconnect()


def open_device(name_or_url: str, store: DeviceStore | None = None, loop: Loop | None = None) -> Device:
    """The device --device names: a name given with --add-device, or a URL
    of a device without a secret (an ESPHome device without a key)."""
    store = store if store is not None else DeviceStore()
    if "://" in name_or_url:
        settings: dict[str, Any] = {"url": name_or_url}
        name = name_or_url
        kept_in = None
    else:
        settings = store.get(name_or_url)
        name = name_or_url
        kept_in = store
    scheme = parse_url(settings["url"])["scheme"]
    if scheme != "esphome" and "secret" not in settings:
        raise DeviceError(f"add the Pi with --add-device NAME {settings['url']} first: it needs a token or key")
    loop = loop or Loop()
    cls = EsphomeDevice if scheme == "esphome" else PiDevice
    return cls(name, settings, kept_in, loop)


# --- finding devices on the network


def discover(seconds: float = 3.0) -> list[tuple[str, str, str]]:
    """The Pis announcing irlingo --serve and the ESPHome devices on the
    local network: (name, URL, what)."""
    try:
        from zeroconf import ServiceBrowser, Zeroconf  # noqa: PLC0415
    except ImportError:
        raise missing("zeroconf") from None
    services = {"_irlingo._tcp.local.": "serve", "_esphomelib._tcp.local.": "esphome"}
    found: dict[str, tuple[str, str, str]] = {}
    zeroconf = Zeroconf()

    class Listener:
        def add_service(self, zc: Any, kind: str, name: str) -> None:
            info = zc.get_service_info(kind, name, timeout=2000)
            if info is None or not info.server:
                return
            host = info.server.rstrip(".")
            scheme = services[kind]
            default = 8237 if scheme == "serve" else ESPHOME_PORT
            port = f":{info.port}" if info.port and info.port != default else ""
            what = "irlingo --serve on a Raspberry Pi" if scheme == "serve" else "ESPHome device"
            found[f"{scheme}://{host}{port}"] = (name.split(".")[0], f"{scheme}://{host}{port}", what)

        def update_service(self, zc: Any, kind: str, name: str) -> None:
            pass

        def remove_service(self, zc: Any, kind: str, name: str) -> None:
            pass

    try:
        browsers = [ServiceBrowser(zeroconf, kind, Listener()) for kind in services]
        time.sleep(seconds)
        for browser in browsers:
            browser.cancel()
    finally:
        zeroconf.close()
    return sorted(found.values(), key=lambda item: item[1])
