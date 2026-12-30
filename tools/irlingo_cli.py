#!/usr/bin/env python3
"""The irlingo command's Python half: recording a remote, finding the remote
that sends a code, sharing a recording and serving Home Assistant on a
Raspberry Pi, and, on any computer, sending, receiving, recording and
identifying through an emitter and receiver on the network (irlingo_net.py):
a Pi with irlingo, or an ESPHome device.

On a Pi, irlingo hands these options over to this script, which reads the codes from
`irlingo --receive` and does the rest with the Home Assistant integration's
own code (custom_components/irlingo: record.py, identify.py and share.py, none
of which needs Home Assistant), so a remote recorded here is the remote Home
Assistant would make of the same presses.

  irlingo --record generic/my_tv --feature key=KEY_POWER,KEY_MUTE
  irlingo --record generic/my_heater --feature mode=HEAT,COOL --feature temperature=16-30
  irlingo --identify
  irlingo --share generic/my_tv
  irlingo --serve
  irlingo --add-device stue-pi serve://irlingo-pi4.local
  irlingo --device stue-pi --remote sony/RM-ED011 --feature key=KEY_POWER
  irlingo --device esphome://ir-blaster.local --identify

The environment says where things are: IRLINGO, the irlingo command, and
IRLINGO_DATADIR, its installed data (conf/remotes/ and identify.json).
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import contextlib
import errno
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import queue
import re
import secrets
import select
import ssl
from statistics import median
import subprocess
import sys
import threading
import time
import types
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import irlingo_net as net  # noqa: E402

# Seconds to wait for a press before giving up
PRESS_TIMEOUT = 60
# The carrier measured is rounded to this (Hz), as Home Assistant rounds it
CARRIER_STEP = 100
MIN_FREQUENCY, MAX_FREQUENCY = 10000, 500000
TYPES = ("climate", "tv", "settopbox", "player", "audio", "projector", "computer", "fan", "light", "other")


class CliError(Exception):
    """Stops the command with a message."""


def integration() -> tuple[types.ModuleType, types.ModuleType, types.ModuleType]:
    """The integration's record, identify and share modules, see
    irlingo_net.integration_module."""
    try:
        return tuple(net.integration_module(name) for name in ("record", "identify", "share"))
    except net.DeviceError as err:
        raise CliError(str(err)) from None


def irlingo_command() -> str:
    return os.environ.get("IRLINGO") or "irlingo"


def user_remotes() -> Path:
    """Where recorded remotes go, and irlingo finds them: $XDG_CONFIG_HOME
    (default ~/.config)/irlingo/remotes/, %APPDATA%\\irlingo\\remotes on Windows."""
    return net.config_dir() / "remotes"


def datadir() -> Path | None:
    """irlingo's installed data, conf/remotes/ and identify.json: where the
    Pi package says (IRLINGO_DATADIR), or in the Python package, next to
    this script."""
    given = os.environ.get("IRLINGO_DATADIR")
    if given:
        return Path(given)
    packaged = HERE / "irlingo_data"
    return packaged if packaged.is_dir() else None


def remote_directories() -> list[Path]:
    """Every directory irlingo finds remotes in, in its order."""
    found = [Path.cwd() / "conf" / "remotes", user_remotes()]
    data = datadir()
    if data is not None:
        found.append(data / "conf" / "remotes")
    return [directory for directory in found if directory.is_dir()]


# Names Windows keeps for devices, which no folder may have there: a
# manufacturer of that name, e.g. aux, is kept in the folder aux_ in the
# Python package and on Windows
RESERVED = {"con", "prn", "aux", "nul"} | {f"{port}{n}" for port in ("com", "lpt") for n in range(1, 10)}


def folder(manufacturer: str, windows: bool | None = None) -> str:
    """The folder of a manufacturer's remotes."""
    windows = sys.platform == "win32" if windows is None else windows
    return f"{manufacturer}_" if windows and manufacturer.lower() in RESERVED else manufacturer


def manufacturer_of(folder_name: str) -> str:
    """The manufacturer whose remotes are in a folder."""
    if folder_name.endswith("_") and folder_name[:-1].lower() in RESERVED:
        return folder_name[:-1]
    return folder_name


def shown(name: str) -> str:
    """manufacturer/model, of a name made from the remote's folder."""
    manufacturer, _, model = name.rpartition("/")
    return f"{manufacturer_of(manufacturer)}/{model}" if manufacturer else name


def find_remote(text: str) -> Path:
    """The remote --remote names, as the C program finds it: a path to a
    file, manufacturer/model, or a file name unique among the remotes."""
    given = Path(text)
    if text.endswith(".json") and given.is_file():
        return given
    directories = remote_directories()
    if "/" in text:
        manufacturer, _, model = text.rpartition("/")
        for directory in directories:
            for name in dict.fromkeys((manufacturer, folder(manufacturer, windows=True))):
                path = directory / name / f"{model}.json"
                if path.is_file():
                    return path
        raise CliError(f"no remote {text}; irlingo --list lists them")
    found = [path for directory in directories for path in sorted(directory.glob(f"*/{text}.json"))]
    names = list(dict.fromkeys(f"{manufacturer_of(path.parent.name)}/{path.stem}" for path in found))
    if not found:
        raise CliError(f"no remote {text}; irlingo --list lists them")
    if len(names) > 1:
        raise CliError(f"{text} is the name of several remotes, give one of them: {', '.join(names)}")
    return found[0]


def remote_name(text: str) -> tuple[str, str]:
    """MANUFACTURER/NAME, generic when only a name is given."""
    manufacturer, _, name = text.rpartition("/")
    manufacturer = manufacturer or "generic"
    for part in (manufacturer, name):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", part):
            raise CliError(
                f"'{text}' is no remote name: use letters, digits, '.', '_', '+' and '-', e.g. generic/my_tv"
            )
    return manufacturer.lower(), name


# --- receiving


class Receiver:
    """The codes `irlingo --receive` prints, one JSON object each, read in the
    background."""

    def __init__(self, receiver: str | None, carrier: str | None, command: list[str] | None = None) -> None:
        if command is None:
            command = [irlingo_command(), "--receive"]
            if receiver:
                command += ["--receiver", receiver]
            if carrier:
                command += ["--carrier", carrier]
        try:
            self._process = subprocess.Popen(command, stdout=subprocess.PIPE, text=True)
        except OSError as err:
            raise CliError(f"cannot run {command[0]}: {err}") from err
        self._codes: queue.Queue[tuple[float, dict[str, Any] | None]] = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        assert self._process.stdout is not None
        try:
            for line in self._process.stdout:
                try:
                    code = json.loads(line)
                except ValueError:
                    continue
                if isinstance(code, dict) and isinstance(code.get("timings"), list):
                    self._codes.put((time.monotonic(), code))
        except (OSError, ValueError):
            pass  # closed
        self._codes.put((time.monotonic(), None))

    def next(self, since: float, timeout: float = PRESS_TIMEOUT) -> dict[str, Any]:
        """The next code received after the time since (time.monotonic())."""
        deadline = time.monotonic() + timeout
        while True:
            try:
                received, code = self._codes.get(timeout=max(0.0, deadline - time.monotonic()))
            except queue.Empty:
                raise CliError(f"no code received in {timeout:.0f} seconds") from None
            if code is None:
                self._codes.put((received, None))
                raise CliError("the receiver stopped; see the message above")
            if received >= since:
                return code

    def close(self) -> None:
        if self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
                self._process.wait()
        if self._process.stdout is not None:
            self._process.stdout.close()


class Carrier:
    """The carrier measured with the codes, if a TSMP receiver measured it."""

    def __init__(self) -> None:
        self.frequencies: list[float] = []
        self.duties: list[float] = []

    def add(self, code: dict[str, Any]) -> None:
        frequency = code.get("measured_frequency")
        if isinstance(frequency, (int, float)) and MIN_FREQUENCY <= frequency <= MAX_FREQUENCY:
            self.frequencies.append(float(frequency))
            duty = code.get("measured_dutycycle")
            if isinstance(duty, (int, float)) and 0 < duty < 1:
                self.duties.append(float(duty))

    def measured(self) -> tuple[int, float] | None:
        if not self.frequencies:
            return None
        duty = round(median(self.duties), 2) if self.duties else 0.5
        return round(median(self.frequencies) / CARRIER_STEP) * CARRIER_STEP, duty


# --- recording


def feature_values(text: str) -> tuple[str, list[str]]:
    """NAME=VALUES of --feature: values separated by commas, and ranges of
    whole numbers such as 16-30."""
    name, _, values = text.partition("=")
    name = name.strip()
    found: list[str] = []
    for value in values.split(","):
        value = value.strip()
        bounds = re.fullmatch(r"(\d+)-(\d+)", value)
        if bounds and int(bounds.group(1)) < int(bounds.group(2)):
            found.extend(str(v) for v in range(int(bounds.group(1)), int(bounds.group(2)) + 1))
        elif value:
            found.append(value)
    if not name or not found:
        raise CliError(f"--feature takes NAME=VALUES, e.g. key=KEY_POWER,KEY_MUTE or temperature=16-30, not '{text}'")
    return name, list(dict.fromkeys(found))


def settings_plan(features: list[tuple[str, list[str]]]) -> list[dict[str, str]]:
    """The states to record of a remote sending all its settings in every
    code: every feature at its first value, then each other value of each
    feature on its own."""
    base = {name: values[0] for name, values in features}
    states = [dict(base)]
    for name, values in features:
        for value in values[1:]:
            states.append(base | {name: value})
    return states


def say(text: str) -> None:
    print(text, flush=True)


def record_key(
    receiver: Receiver,
    record: types.ModuleType,
    carrier: Carrier,
    key: str,
    recorded: Sequence[tuple[str, Sequence[int]]] = (),
) -> tuple[list[int], list[int] | None]:
    """A key's code from two presses that agree, as Home Assistant records
    it: when they differ, a third press tells a remote with a toggle bit
    (the same as the first: the two codes it sends in turn) from a press
    received in part (the same as the second). A first press of a key
    already recorded is not taken: e.g. the last key pressed once too often."""
    presses: list[list[int]] = []
    since = time.monotonic()
    while True:
        code = receiver.next(since)
        since = time.monotonic()
        durations = record.received_code(code["timings"])
        if durations is None:
            continue  # a repeat code or a stray pulse
        if not presses:
            earlier = next((name for name, done in recorded if record.same_key(done, durations)), None)
            if earlier is not None:
                say(f"  that was {earlier}, recorded already: press {key}")
                continue
        carrier.add(code)
        presses.append(durations)
        if len(presses) == 1:
            say(f"  and {key} once more")
            continue
        if len(presses) == 2:
            if record.same_key(presses[0], presses[1]):
                return record.fuller(presses[0], presses[1]), None
            say(f"  the two presses differ: {key} a third time")
            continue
        if record.same_key(presses[2], presses[0]) and not record.same_key(presses[2], presses[1]):
            return record.fuller(presses[0], presses[2]), presses[1]
        if record.same_key(presses[2], presses[1]):
            return record.fuller(presses[1], presses[2]), None
        presses = []
        say(f"  three different codes: press {key} again, twice")


def record_setting(receiver: Receiver, record: types.ModuleType, carrier: Carrier) -> list[int]:
    """The code a remote sends with all its settings, from one press."""
    since = time.monotonic()
    while True:
        code = receiver.next(since)
        since = time.monotonic()
        durations = record.received_settings(code["timings"])
        if durations is not None:
            carrier.add(code)
            return durations


def describe(state: dict[str, str]) -> str:
    return ", ".join(f"{name} {value}" for name, value in state.items())


def record_remote(args: argparse.Namespace, receiver: Receiver | None = None) -> Path:
    """Record a remote as --feature says, write it and its captures to the
    user's remotes, and return the remote's path."""
    record, _, _ = integration()
    manufacturer, name = remote_name(args.record)
    if not args.feature:
        raise CliError("--record needs the keys or settings to record, e.g. --feature key=KEY_POWER,KEY_MUTE")
    features = [feature_values(text) for text in args.feature]
    names = [feature for feature, _ in features]
    if len(set(names)) != len(names):
        raise CliError("give each feature once, with all its values")
    keys = names == ["key"]
    remote_types = [args.type] if args.type else (["climate"] if "temperature" in names else ["other"])
    description = args.description or f"{manufacturer} {name}, recorded with irlingo --record"
    where = f"through {args.device}" if getattr(args, "device", None) else "on a Raspberry Pi"
    header = f"{manufacturer} {name}, recorded {where}, with irlingo --record"
    directory = user_remotes() / folder(manufacturer)
    path = directory / f"{name}.json"
    if path.exists() and not args.replace:
        raise CliError(f"{path} exists: give another name, or --replace to record it again")

    own = receiver is None
    if own:
        receiver = make_receiver(args)
    carrier = Carrier()
    try:
        if keys:
            say("Point the remote at the receiver from 10 to 30 cm, and press each key twice.")
            codes: list[tuple[str, list[int]]] = []
            toggles: dict[str, list[int]] = {}
            values = features[0][1]
            for number, key in enumerate(values, 1):
                say(f"Press {key} ({number} of {len(values)})")
                code, toggled = record_key(receiver, record, carrier, key, codes)
                codes.append((key, code))
                if toggled is not None:
                    toggles[key] = toggled
                    say(f"  {key}: two codes, sent in turn (a toggle bit)")
        else:
            states = settings_plan(features)
            say(f"Point the remote at the receiver from 10 to 30 cm. For each of the {len(states)} states, set the")
            say("remote to it and press a button that sends it, e.g. temperature up, then down again.")
            recorded: list[tuple[dict[str, str], list[int]]] = []
            for number, state in enumerate(states, 1):
                say(f"Set {describe(state)} ({number} of {len(states)})")
                recorded.append((state, record_setting(receiver, record, carrier)))
    finally:
        if own:
            receiver.close()

    measured = carrier.measured()
    frequency, dutycycle = args.frequency or record.FREQUENCY, record.DUTYCYCLE
    if measured is not None:
        if not args.frequency:
            frequency = measured[0]
        dutycycle = measured[1]
        say(f"Carrier measured: {measured[0]} Hz, duty cycle {round(measured[1] * 100)} %")
    else:
        say(f"Carrier: {frequency} Hz (not measured; connect a TSMP receiver to measure it, or give --frequency)")

    try:
        if keys:
            remote = record.derive_remote(codes, description, remote_types, frequency, toggles, dutycycle)
            captures = record.captures_text(codes, header, frequency, toggles, measured)
        else:
            remote = record.derive_settings_remote(recorded, description, frequency, dutycycle)
            data = json.loads(remote)
            data["types"] = remote_types
            remote = record._ir2irlingo().to_json(data) + "\n"
            recording = record.SettingsRecording(header, frequency=frequency, measured=measured)
            for state, code in recorded:
                recording.put(state, code)
            captures = recording.text()
    except record.RecordError as err:
        raise CliError(f"cannot make a remote of these codes: {err}") from err

    directory.mkdir(parents=True, exist_ok=True)
    path.write_text(remote, encoding="utf-8")
    path.with_suffix(".jsonl").write_text(captures, encoding="utf-8")
    say(f"Saved {manufacturer}/{name} in {path}")
    first = features[0][0] + "=" + features[0][1][0] if keys else None
    example = f"irlingo --remote {manufacturer}/{name} " + (
        f"--feature {first}" if keys else " ".join(f"--feature {n}={v[0]}" for n, v in features)
    )
    say(f"Send it with: {example}")
    if not args.no_test and sys.stdin.isatty():
        test_send(manufacturer, name, features, keys, args)
    say(f"Share it with irlingo, so others get it too: irlingo --share {manufacturer}/{name}")
    return path


def test_send(
    manufacturer: str, name: str, features: list[tuple[str, list[str]]], keys: bool, args: argparse.Namespace
) -> None:
    """Offer to send a key, or the first state, to try the remote."""
    feature = [f"{features[0][0]}={features[0][1][0]}"] if keys else [f"{n}={v[0]}" for n, v in features]
    answer = input(f"Send {' '.join(feature)} now to try it? [Y/n] ").strip().lower()
    if answer not in ("", "y", "yes"):
        return
    if getattr(args, "device", None):
        device = open_device(args)
        try:
            send_remote(device, f"{manufacturer}/{name}", feature)
        finally:
            device.close()
        sent = True
    else:
        command = [irlingo_command(), "--remote", f"{manufacturer}/{name}"]
        for value in feature:
            command += ["--feature", value]
        if args.transmitter:
            command += ["--transmitter", args.transmitter]
        sent = subprocess.run(command, check=False).returncode == 0
    if sent:
        say("Sent. Did the device react? If not, record the remote again with a TSMP receiver for the carrier.")


# --- devices on the network


def open_device(args: argparse.Namespace) -> net.Device:
    try:
        return net.open_device(args.device)
    except net.DeviceError as err:
        raise CliError(str(err)) from None


def make_receiver(args: argparse.Namespace) -> Any:
    """The receiver --record and --identify read: the device's, or the
    Pi's own through irlingo --receive."""
    if getattr(args, "device", None):
        device = open_device(args)
        receiver = device.receiver()
        close = receiver.close

        def closed() -> None:
            close()
            device.close()

        receiver.close = closed  # type: ignore[method-assign]
        return receiver
    return Receiver(args.receiver, args.carrier)


def load_remote(text: str) -> Any:
    encoder = net.integration_module("encoder")
    path = find_remote(text)
    try:
        return encoder.Remote(json.loads(path.read_text(encoding="utf-8")), str(path))
    except (OSError, ValueError) as err:
        raise CliError(f"cannot read {path}: {err}") from err


def send_remote(device: net.Device, name: str, features: Sequence[str]) -> None:
    """Send a remote's key or settings through a device."""
    encoder = net.integration_module("encoder")
    remote = load_remote(name)
    requested: dict[str, str] = {}
    for text in features:
        feature, _, value = text.partition("=")
        if not value:
            raise CliError(f"--feature takes NAME=VALUE, not '{text}'")
        requested[feature.strip()] = value.strip()
    try:
        timings = remote.timings(remote.encode(requested))
    except encoder.EncodeError as err:
        raise CliError(f"{name}: {err}") from err
    try:
        device.send(remote.frequency, timings)
    except net.DeviceError as err:
        raise CliError(str(err)) from None


def remote_help(name: str) -> None:
    """The features of a remote and their values, as irlingo --remote R --help."""
    path = find_remote(name)
    remote = load_remote(name)
    say(f"Features in config file {path}:")
    for feature, values in remote.features.items():
        say(f"       {feature}:")
        for value in values:
            say(f"              {value}")


def list_remotes() -> None:
    """Every remote irlingo finds, as manufacturer/model."""
    seen: set[str] = set()
    for directory in remote_directories():
        for path in sorted(directory.glob("*/*.json")):
            name = f"{manufacturer_of(path.parent.name)}/{path.stem}"
            if name not in seen:
                seen.add(name)
                print(name)


def parse_durations(text: str) -> list[int]:
    """The DURATIONS of --send-raw, marks positive and spaces negative."""
    try:
        values = [abs(int(value)) for value in text.replace(" ", "").split(",") if value]
    except ValueError:
        raise CliError(f"DURATIONS are whole microseconds separated by commas, not '{text}'") from None
    if not values or not all(values):
        raise CliError("DURATIONS are whole microseconds above 0, separated by commas")
    return [value if number % 2 == 0 else -value for number, value in enumerate(values)]


def receive(args: argparse.Namespace) -> int:
    """Print every code the device receives, one JSON line each."""
    receiver = make_receiver(args)
    say(f"Receiving from {args.device}; press the remote's keys, Ctrl+C to stop")
    try:
        since = time.monotonic()
        while True:
            try:
                code = receiver.next(since, timeout=args.timeout)
            except net.Silence:
                continue  # until stopped
            except net.DeviceError as err:
                raise CliError(str(err)) from None
            since = time.monotonic()
            print(json.dumps(code), flush=True)
    finally:
        receiver.close()


def add_device(args: argparse.Namespace) -> None:
    """Name a device, ask for its token or key, connect once and keep what
    the connection showed."""
    import getpass  # noqa: PLC0415

    name, url = args.add_device
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name) or "://" in name:
        raise CliError(f"'{name}' is no device name: use letters, digits, '.', '_' and '-'")
    try:
        parts = net.parse_url(url)
    except net.DeviceError as err:
        raise CliError(str(err)) from None
    settings: dict[str, Any] = {"url": url}
    if parts["scheme"] == "serve":
        say(f"The token of irlingo --serve on {parts['host']}: sudo cat /etc/irlingo/token on the Pi.")
        settings["secret"] = getpass.getpass("Token (not shown): ").strip()
        if not settings["secret"]:
            raise CliError("a token is needed")
    elif parts["scheme"] == "ssh":
        try:
            private, line = net.integration_module("raspberry_pi").ssh_key("irlingo-cli")
        except ImportError:
            raise CliError(str(net.missing("asyncssh"))) from None
        settings["secret"] = private
        say(f"A key of its own for irlingo; add this line to ~/.ssh/authorized_keys of {parts['user']} on the Pi,")
        say("which lets it run only irlingo's send and receive commands:")
        say("")
        say(line)
        say("")
        input("Press Enter when it is added... ")
    else:
        say(f"The encryption key of {parts['host']}: api: encryption: key: in its ESPHome configuration.")
        settings["secret"] = getpass.getpass("Encryption key (not shown; Enter for a device without one): ").strip()
        if not settings["secret"]:
            if not args.insecure:
                raise CliError("a device without an encryption key talks unencrypted; give --insecure to add it anyway")
            del settings["secret"]
    store = net.DeviceStore()
    esphome = parts["scheme"] == "esphome"
    device = (net.EsphomeDevice if esphome else net.PiDevice)(name, settings, None, net.Loop())
    try:
        version = device.version()
        details = ""
        if esphome:
            details = "; " + ", ".join(f"{entity} ({what})" for entity, what in device.entities())
    except net.DeviceError as err:
        raise CliError(f"cannot use {url}: {err}") from None
    finally:
        device.close()
    where = store.put(name, device.settings)
    say(f"Added {name}: {version}{details}")
    if device.settings.get("fingerprint"):
        say(f"Its certificate, kept for the next connections: {device.settings['fingerprint']}")
        say("(sudo irlingo --fingerprint on the Pi prints it, to compare)")
    if device.settings.get("host_key"):
        say(f"Its SSH host key, kept for the next connections: {device.settings['host_key']}")
    say(f"The secret is in {where}.")
    say(f"Use it with --device {name}")


def list_devices() -> None:
    try:
        devices = net.DeviceStore().load()
    except net.DeviceError as err:
        raise CliError(str(err)) from None
    if not devices:
        say("No devices yet; irlingo --discover finds them, irlingo --add-device NAME URL adds one.")
    for name, settings in sorted(devices.items()):
        print(f"{name}  {settings.get('url', '')}")


def discover() -> None:
    say("Looking for irlingo on Raspberry Pis and ESPHome devices for 3 seconds...")
    try:
        found = net.discover()
    except net.DeviceError as err:
        raise CliError(str(err)) from None
    if not found:
        say("None found on this network.")
    for name, url, what in found:
        print(f"{url}  {name}, {what}")
    if found:
        say("Add one with: irlingo --add-device NAME URL")


# --- identifying


def key_name(path: Path, number: int) -> str:
    try:
        keys = json.loads(path.read_text(encoding="utf-8")).get("features", {}).get("key", {})
        return list(keys)[number]
    except (OSError, ValueError, AttributeError, IndexError):
        return f"key {number + 1}"


def identify(args: argparse.Namespace, receiver: Receiver | None = None) -> int:
    """Name the remotes that sent every key pressed so far, as Home
    Assistant's Find the remote does: each new key narrows them down, a
    held or repeated key changes nothing, and a key none of them sends
    starts again."""
    record, identify_module, _ = integration()
    directories = remote_directories()
    if not directories:
        raise CliError("no remotes installed; add some with irlingo-remotes")
    say("Loading the remotes...")
    matcher = identify_module.load_matcher(directories)
    own = receiver is None
    if own:
        receiver = make_receiver(args)
    say("Press a key on the remote, Ctrl+C to stop")
    found_any = False
    # the remotes that sent every key pressed, with the names of those keys
    candidates: dict[str, list[str]] | None = None
    last: list[tuple[str, int | None]] = []
    try:
        since = time.monotonic()
        while True:
            try:
                code = receiver.next(since, timeout=args.timeout)
            except (CliError, net.DeviceError):
                break
            since = time.monotonic()
            if record.received_code(code["timings"]) is None:
                continue  # a repeat code of a held key, or a stray pulse
            matches = matcher.match(code["timings"])
            carrier = f" (carrier {code['measured_frequency']} Hz)" if "measured_frequency" in code else ""
            if not matches:
                say(f"No remote sends this code{carrier}, {len(code['timings'])} marks and spaces")
                continue
            found_any = True
            if matches == last:
                continue  # the same key again
            last = matches
            keys: dict[str, list[str]] = {}
            for name, number in matches:
                known = keys.setdefault(name, list((candidates or {}).get(name, [])))
                path = next((d / f"{name}.json" for d in directories if (d / f"{name}.json").is_file()), None)
                key = key_name(path, number) if number is not None and path else None
                if key is not None and key not in known:
                    known.append(key)
            narrowed = candidates is not None and any(name in candidates for name in keys)
            if candidates is not None and not narrowed:
                found = f"{len(candidates)} remote{'s' if len(candidates) != 1 else ''}"
                say(f"None of the {found} found so far sends this code; starting again")
            if narrowed:
                keys = {name: value for name, value in keys.items() if name in candidates}
            candidates = keys
            say(f"{len(candidates)} remote{'s' if len(candidates) != 1 else ''} sent every key so far{carrier}:")
            for name, names in list(candidates.items())[: args.limit]:
                say(f"  {shown(name)}" + (f"  {', '.join(names)}" if names else ""))
            if len(candidates) > args.limit:
                say(f"  and {len(candidates) - args.limit} more; press another key to narrow them down")
    finally:
        if own:
            receiver.close()
    return 0 if found_any else 1


# --- sharing


def share(args: argparse.Namespace) -> str:
    """Print the link to share a recorded remote."""
    _, _, share_module = integration()
    manufacturer, name = remote_name(args.share)
    path = user_remotes() / folder(manufacturer) / f"{name}.json"
    captures_path = path.with_suffix(".jsonl")
    if not captures_path.is_file():
        raise CliError(f"{manufacturer}/{name} was not recorded with irlingo --record: {captures_path} is missing")
    captures = captures_path.read_text(encoding="utf-8")
    remote: dict[str, Any] = {}
    if path.is_file():
        remote = json.loads(path.read_text(encoding="utf-8"))
    remote_types = [t for t in remote.get("types", []) if t in TYPES]
    keys = list((remote.get("features") or {}).get("key", {}))
    url, carried = share_module.share_url(
        f"{manufacturer}/{name}", keys, share_module.with_types(captures, remote_types), remote_types
    )
    say("Open this link in a browser, on any computer or phone, check the form and submit it:")
    say("")
    say(url)
    say("")
    if not carried:
        say(f"The recording is too long for the link: attach {captures_path} to the form's Captures field.")
    say("irlingo turns it into a remote for everyone; nothing is sent until you submit the form.")
    return url


# --- serving


SERVE_PORT = 8237
TOKEN_FILE = Path("/etc/irlingo/token")
# The certificate --serve answers with, and its key: made at the first start,
# next to the token; clients keep its fingerprint at their first connection
CERTIFICATE = "serve.crt"
CERTIFICATE_KEY = "serve.key"
# Seconds between empty lines on a quiet /receive stream, so both ends notice
# a connection that is gone
KEEPALIVE = 30
# Seconds a client may take to start TLS
HANDSHAKE_TIMEOUT = 15
MAX_BODY = 65536


def serve_token(path: Path) -> str:
    """The token clients must give, made the first time and kept in path."""
    if path.is_file():
        token = path.read_text(encoding="utf-8").strip()
        if token:
            return token
    token = secrets.token_urlsafe(24)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write(token + "\n")
    say(f"New token, in {path}; give it to Home Assistant when adding the Raspberry Pi:")
    say(f"  {token}")
    return token


def serve_certificate(token_file: Path) -> tuple[Path, Path]:
    """The certificate and key of --serve, next to the token file: a
    self-signed one made with openssl the first time, for 100 years (a
    certificate on the local network cannot come from a public authority;
    clients pin it instead)."""
    certificate = token_file.parent / CERTIFICATE
    key = token_file.parent / CERTIFICATE_KEY
    if certificate.is_file() and key.is_file():
        return certificate, key
    certificate.parent.mkdir(parents=True, exist_ok=True)
    key.unlink(missing_ok=True)
    os.close(os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))  # private before openssl writes it
    command = [
        "openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
        "-nodes", "-days", "36500", "-subj", "/CN=irlingo", "-keyout", str(key), "-out", str(certificate),
    ]  # fmt: skip
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        raise CliError("--serve needs openssl to make its certificate: sudo apt install openssl") from None
    if result.returncode:
        key.unlink(missing_ok=True)
        raise CliError(f"openssl could not make the certificate: {result.stderr.strip()}")
    key.chmod(0o600)
    say(f"New certificate, in {certificate}; its fingerprint:")
    say(f"  {fingerprint(certificate)}")
    return certificate, key


def fingerprint(certificate: Path) -> str:
    """The SHA-256 fingerprint of a PEM certificate, as AA:BB:..."""
    der = ssl.PEM_cert_to_DER_cert(certificate.read_text(encoding="ascii"))
    return ":".join(f"{byte:02X}" for byte in hashlib.sha256(der).digest())


class IrlingoServer(ThreadingHTTPServer):
    """irlingo's emitter and receiver on the local network, for Home Assistant
    and others: GET /version, POST /send {"frequency": HZ, "timings": [...]}
    and GET /receive, a stream of the codes received as JSON lines. Only over
    HTTPS, and every request carries the token: "Authorization: Bearer TOKEN"."""

    daemon_threads = True

    def __init__(
        self, address: tuple[str, int], token: str, certificate: tuple[Path, Path], args: argparse.Namespace
    ) -> None:
        super().__init__(address, ServeHandler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(*certificate)
        # the handshake happens in the request's thread, so a slow client
        # does not hold up the others
        self.socket = context.wrap_socket(self.socket, server_side=True, do_handshake_on_connect=False)
        self.token = token
        self.args = args


class ServeHandler(BaseHTTPRequestHandler):
    server: IrlingoServer
    server_version = "irlingo"

    def setup(self) -> None:
        super().setup()
        try:
            self.request.settimeout(HANDSHAKE_TIMEOUT)
            self.request.do_handshake()
            self.request.settimeout(None)
        except (OSError, ssl.SSLError):
            self.close_connection = True
            self.rfile = io.BytesIO()  # nothing to handle: plain HTTP, or a client gone

    def handle(self) -> None:
        with contextlib.suppress(ssl.SSLError, ConnectionError):  # a client gone mid-request
            super().handle()

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        if self.server.args.verbose:
            super().log_message(format, *args)

    def _reply(self, status: int, body: dict[str, Any] | None = None) -> None:
        data = json.dumps(body).encode() if body is not None else b""
        self.send_response(status)
        if body is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _authorized(self) -> bool:
        given = self.headers.get("Authorization", "")
        if hmac.compare_digest(given.encode(), f"Bearer {self.server.token}".encode()):
            return True
        self._reply(401, {"error": "a token is needed: Authorization: Bearer TOKEN"})
        return False

    def do_GET(self) -> None:  # noqa: N802
        if not self._authorized():
            return
        if self.path == "/version":
            result = subprocess.run([irlingo_command(), "--version"], capture_output=True, text=True, check=False)
            self._reply(200, {"version": result.stdout.strip().removeprefix("irlingo ")})
        elif self.path == "/receive":
            self._receive()
        else:
            self._reply(404, {"error": f"no {self.path}"})

    def do_POST(self) -> None:  # noqa: N802
        if not self._authorized():
            return
        if self.path != "/send":
            self._reply(404, {"error": f"no {self.path}"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                raise ValueError("no body, or too long")
            body = json.loads(self.rfile.read(length))
            frequency = body["frequency"]
            timings = body["timings"]
            if not isinstance(frequency, int) or not all(isinstance(t, int) and t for t in timings) or not timings:
                raise ValueError("frequency and timings must be whole numbers")
        except (ValueError, KeyError, TypeError) as err:
            self._reply(400, {"error": f"POST /send takes {{'frequency': HZ, 'timings': [...]}}: {err}"})
            return
        command = [irlingo_command(), "--send-raw", str(frequency), ",".join(str(t) for t in timings)]
        if self.server.args.transmitter:
            command += ["--transmitter", self.server.args.transmitter]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode:
            self._reply(500, {"error": (result.stdout + result.stderr).strip()})
        else:
            self._reply(204)

    def _receive(self) -> None:
        """Stream the codes received until the client goes."""
        command = [irlingo_command(), "--receive"]
        for option in ("receiver", "carrier"):
            if getattr(self.server.args, option):
                command += [f"--{option}", getattr(self.server.args, option)]
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        assert process.stdout is not None
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        try:
            while True:
                ready, _, _ = select.select([process.stdout], [], [], KEEPALIVE)
                line = process.stdout.readline() if ready else "\n"
                if not line:
                    break  # the receiver stopped
                self.wfile.write(line.encode())
                self.wfile.flush()
        except OSError:
            pass  # the client went
        finally:
            process.terminate()
            process.wait()
            process.stdout.close()
        self.close_connection = True


def serve(args: argparse.Namespace) -> IrlingoServer:
    """The server of --serve, listening, not yet serving."""
    token = serve_token(Path(args.token_file))
    certificate = serve_certificate(Path(args.token_file))
    server = IrlingoServer((args.bind, args.port), token, certificate, args)
    say(f"irlingo serves its emitter and receiver over HTTPS on port {server.server_address[1]}; Ctrl+C to stop")
    return server


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="irlingo", description=__doc__.split("\n\n")[0], add_help=False)
    p.add_argument("--help", "-h", action="store_true", help="this help; after --remote, the remote's features")
    p.add_argument("--device", "-d", help="the emitter and receiver to use: a name from --devices, or a URL")
    p.add_argument("--insecure", action="store_true", help="add an ESPHome device without an encryption key")
    what = p.add_mutually_exclusive_group()
    what.add_argument("--remote", "-r", help="send a key or settings of this remote, with --feature")
    what.add_argument("--send-raw", nargs=2, metavar=("FREQUENCY", "DURATIONS"), help="send a code as it is")
    what.add_argument("--receive", action="store_true", help="print every code received, one JSON line each")
    what.add_argument("--list", "-l", action="store_true", help="list every remote irlingo finds")
    what.add_argument("--discover", action="store_true", help="find Pis with irlingo and ESPHome devices")
    what.add_argument("--add-device", nargs=2, metavar=("NAME", "URL"), help="name a device and keep its key")
    what.add_argument("--devices", action="store_true", help="list the devices added")
    what.add_argument("--remove-device", metavar="NAME", help="forget a device and its key")
    what.add_argument("--version", action="store_true", help="print irlingo's version")
    what.add_argument("--record", metavar="MANUFACTURER/NAME", help="record a remote")
    what.add_argument("--identify", action="store_true", help="find the remotes sending a key's code")
    what.add_argument("--share", metavar="MANUFACTURER/NAME", help="print the link to share a recorded remote")
    what.add_argument("--serve", action="store_true", help="serve the emitter and receiver on the local network")
    what.add_argument("--fingerprint", action="store_true", help="print the fingerprint of --serve's certificate")
    p.add_argument("--port", type=int, default=SERVE_PORT, help="the port --serve listens on")
    p.add_argument("--bind", default="", help="the address --serve listens on, default every one")
    p.add_argument("--token-file", default=str(TOKEN_FILE), help="where --serve keeps its token")
    p.add_argument(
        "--feature", "-f", action="append", metavar="NAME=VALUES", help="the key or settings to send, or to record"
    )
    p.add_argument("--type", choices=TYPES, help="the type of device the remote controls")
    p.add_argument("--description", help="the remote's description")
    p.add_argument("--frequency", type=int, help="the carrier frequency in Hz, when no TSMP receiver measures it")
    p.add_argument("--replace", action="store_true", help="record a remote recorded before again")
    p.add_argument("--no-test", action="store_true", help="do not offer to send a key afterwards")
    p.add_argument("--receiver", help="the LIRC device of the IR receiver")
    p.add_argument("--carrier", help="the LIRC device of a TSMP learning receiver")
    p.add_argument("--transmitter", "-t", help="the LIRC device of the IR transmitter, for the test send")
    p.add_argument("--limit", type=int, default=10, help="remotes listed per code with --identify")
    p.add_argument("--timeout", type=float, default=3600, help=argparse.SUPPRESS)
    p.add_argument("--verbose", "-v", help=argparse.SUPPRESS)
    return p


def version() -> str:
    """irlingo's version: the Python package's, else the C program's."""
    from importlib import metadata  # noqa: PLC0415

    with contextlib.suppress(metadata.PackageNotFoundError):
        return metadata.version("irlingo")
    with contextlib.suppress(OSError):
        result = subprocess.run([irlingo_command(), "--version"], capture_output=True, text=True, check=False)
        if result.returncode == 0:
            return result.stdout.strip().removeprefix("irlingo ")
    return "unknown"


def local_program() -> str | None:
    """The C program for the IR devices of this computer, if installed: on
    Linux, from the Raspberry Pi package or a build."""
    given = os.environ.get("IRLINGO")
    candidates = [given] if given else ["/usr/bin/irlingo", "/usr/local/bin/irlingo"]
    for candidate in candidates:
        path = Path(candidate)
        if path.is_file() and os.access(path, os.X_OK):
            with contextlib.suppress(OSError), path.open("rb") as file:
                if file.read(4) == b"\x7fELF":  # the program, not a Python launcher
                    return str(path)
    return None


def run_locally(argv: list[str]) -> int:
    """Send or receive with this computer's own IR devices, through the C program."""
    program = local_program()
    if program is None:
        raise CliError(
            "this computer has no irlingo IR devices: give --device, a Pi with irlingo or an ESPHome "
            "device (irlingo --discover finds them, irlingo --devices lists those added)"
        )
    return subprocess.run([program, *argv], check=False).returncode


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    p = parser()
    args = p.parse_args(argv)
    try:
        if args.help and args.remote:
            remote_help(args.remote)
            return 0
        if args.help or not any(
            getattr(args, option)
            for option in (
                "remote", "send_raw", "receive", "list", "discover", "add_device", "devices", "remove_device",
                "version", "record", "identify", "share", "serve", "fingerprint",
            )
        ):  # fmt: skip
            p.print_help()
            return 0 if args.help else 2
        if args.version:
            print(f"irlingo {version()}")
            return 0
        if args.list:
            list_remotes()
            return 0
        if args.discover:
            discover()
            return 0
        if args.add_device:
            add_device(args)
            return 0
        if args.devices:
            list_devices()
            return 0
        if args.remove_device:
            try:
                net.DeviceStore().remove(args.remove_device)
            except net.DeviceError as err:
                raise CliError(str(err)) from None
            say(f"Removed {args.remove_device} and its key.")
            return 0
        if args.remote or args.send_raw or args.receive:
            if not args.device:
                return run_locally(argv)
            if args.receive:
                return receive(args)
            device = open_device(args)
            try:
                if args.remote:
                    send_remote(device, args.remote, args.feature or [])
                else:
                    frequency, durations = args.send_raw
                    if not frequency.isdigit():
                        raise CliError(f"FREQUENCY is the carrier in Hz, not '{frequency}'")
                    try:
                        device.send(int(frequency), parse_durations(durations))
                    except net.DeviceError as err:
                        raise CliError(str(err)) from None
            finally:
                device.close()
            return 0
        if args.record:
            record_remote(args)
            return 0
        if args.identify:
            return identify(args)
        if args.fingerprint:
            print(fingerprint(serve_certificate(Path(args.token_file))[0]))
            return 0
        if args.serve:
            with serve(args) as server:
                server.serve_forever()
            return 0
        share(args)
        return 0
    except (CliError, net.DeviceError) as err:
        print(f"irlingo: {err}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


def run() -> None:
    """The console script of the Python package."""
    try:
        sys.exit(main())
    except OSError as err:
        # The reader of the output stopped, e.g. irlingo --list | head: a
        # broken pipe, on Windows "Invalid argument" (EINVAL)
        if not isinstance(err, BrokenPipeError):
            if err.errno != errno.EINVAL:
                raise
            try:
                sys.stdout.flush()
            except OSError:
                pass
            else:
                raise  # not the output
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(1)


if __name__ == "__main__":
    run()
