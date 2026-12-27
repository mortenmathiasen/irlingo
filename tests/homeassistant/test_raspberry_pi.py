"""A Raspberry Pi with irlingo as Home Assistant's infrared emitter and
receiver: the config flow (SSH, irlingo --serve, found on the network), the
entities, and both transports against real servers on 127.0.0.1 standing in
for irlingo on the Pi."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from ipaddress import ip_address
import json
import ssl
import subprocess
from typing import Any
from unittest.mock import patch

from aiohttp import ClientSession, web
import asyncssh
from homeassistant.components.infrared import InfraredReceivedSignal
from homeassistant.components.infrared.const import DATA_COMPONENT
from homeassistant.config_entries import SOURCE_USER, SOURCE_ZEROCONF, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.irlingo import infrared, raspberry_pi
from custom_components.irlingo.const import DOMAIN
from custom_components.irlingo.device import IrlingoCommand
from custom_components.irlingo.raspberry_pi import (
    CONF_FINGERPRINT,
    CONF_HOST,
    CONF_HOST_KEY,
    CONF_PI,
    CONF_PORT,
    CONF_PRIVATE_KEY,
    CONF_TOKEN,
    CONF_TRANSPORT,
    CONF_USERNAME,
    SERVE,
    SSH,
    PiError,
    ServeTransport,
    SshTransport,
)

NEC = [9000, -4500, 560, -560, 560, -1690, 560]


class FakeTransport(raspberry_pi.PiTransport):
    """irlingo on a Pi, in memory."""

    def __init__(self, data: dict[str, Any], *_: Any) -> None:
        self.data = data
        self.sent: list[tuple[int, list[int]]] = []
        self.lines: asyncio.Queue[str | Exception | None] = asyncio.Queue()
        self.closed = False
        self.receiving = 0  # streams open
        self.fail_version = False
        self.host_key = "ssh-ed25519 AAAAseen"
        self.fingerprint = data.get(CONF_FINGERPRINT) or "AA:BB"  # the certificate seen
        FakeTransport.last = self

    async def version(self) -> str:
        if self.fail_version:
            raise PiError("no route to host")
        return "4.0.0"

    async def send(self, frequency: int, timings: list[int]) -> None:
        if frequency == 1:
            raise PiError("Cannot open /dev/lirc0")
        self.sent.append((frequency, list(timings)))

    async def receive(self) -> AsyncIterator[str]:
        self.receiving += 1
        try:
            while (line := await self.lines.get()) is not None:
                if isinstance(line, Exception):
                    raise line
                yield line
        finally:
            self.receiving -= 1

    async def close(self) -> None:
        self.closed = True


def pi_entry(hass: HomeAssistant, transport: str = SERVE) -> MockConfigEntry:
    data = {CONF_TRANSPORT: transport, CONF_HOST: "pi.local", CONF_PORT: 8237, CONF_TOKEN: "t"}
    if transport == SSH:
        data = {CONF_TRANSPORT: SSH, CONF_HOST: "pi.local", CONF_PORT: 22, CONF_USERNAME: "pi", CONF_PRIVATE_KEY: "k"}
    entry = MockConfigEntry(domain=DOMAIN, title="Raspberry Pi pi.local", unique_id="pi.local", data={CONF_PI: data})
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def fake_transport():
    with (
        patch("custom_components.irlingo.ServeTransport", FakeTransport),
        patch("custom_components.irlingo.SshTransport", FakeTransport),
    ):
        yield


# --- config flow


async def test_ssh_flow(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["step_id"] == "user"
    assert result["menu_options"] == ["raspberry_pi"]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "raspberry_pi"})
    assert result["menu_options"] == ["pi_ssh", "pi_serve"]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "pi_ssh"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: " pi.local ", CONF_USERNAME: "pi", CONF_PORT: 22}
    )
    assert result["step_id"] == "pi_ssh_key"
    line = result["description_placeholders"]["authorized_key"]
    assert line.startswith('command="irlingo --ssh",no-port-forwarding,')
    assert " ssh-ed25519 " in line

    with patch("custom_components.irlingo.config_flow.SshTransport", FakeTransport):
        FakeTransport.fail = True
        with patch.object(FakeTransport, "version", side_effect=PiError("refused")):
            result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        assert result["errors"] == {"base": "pi_cannot_connect"}
        assert result["description_placeholders"]["error"] == "refused"
        with patch("custom_components.irlingo.SshTransport", FakeTransport):
            result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
            await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Raspberry Pi pi.local"
    pi = result["data"][CONF_PI]
    assert pi[CONF_TRANSPORT] == SSH
    assert pi[CONF_HOST_KEY] == "ssh-ed25519 AAAAseen"
    assert pi[CONF_PRIVATE_KEY].startswith("-----BEGIN OPENSSH PRIVATE KEY-----")


async def test_serve_flow(hass: HomeAssistant, emitter) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert "raspberry_pi" in result["menu_options"]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "raspberry_pi"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "pi_serve"})
    with patch("custom_components.irlingo.config_flow.ServeTransport", FakeTransport):
        with patch.object(FakeTransport, "version", side_effect=PiError("refused the token")):
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {CONF_HOST: "10.0.0.9", CONF_PORT: 8237, CONF_TOKEN: "bad"}
            )
        assert result["errors"] == {"base": "pi_cannot_connect"}
        with patch("custom_components.irlingo.ServeTransport", FakeTransport):
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {CONF_HOST: "10.0.0.9", CONF_PORT: 8237, CONF_TOKEN: " good "}
            )
            await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        CONF_PI: {
            CONF_TRANSPORT: SERVE,
            CONF_HOST: "10.0.0.9",
            CONF_PORT: 8237,
            CONF_TOKEN: "good",
            CONF_FINGERPRINT: "AA:BB",  # kept at the first connection
        }
    }
    assert result["description"] == "pi_serve"
    assert result["description_placeholders"] == {"fingerprint": "AA:BB"}


def discovery(address: str = "10.0.0.9") -> ZeroconfServiceInfo:
    return ZeroconfServiceInfo(
        ip_address=ip_address(address),
        ip_addresses=[ip_address(address)],
        port=8237,
        hostname="raspberrypi.local.",
        type="_irlingo._tcp.local.",
        name="irlingo on raspberrypi._irlingo._tcp.local.",
        properties={},
    )


async def test_zeroconf(hass: HomeAssistant, fake_transport) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_ZEROCONF}, data=discovery())
    assert result["step_id"] == "pi_serve_token"
    assert result["description_placeholders"]["host"] == "10.0.0.9"
    with patch("custom_components.irlingo.config_flow.ServeTransport", FakeTransport):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_TOKEN: "abc"})
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Raspberry Pi raspberrypi"
    entry = hass.config_entries.async_entries(DOMAIN)[0]

    # Found again at another address: the entry follows it
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_ZEROCONF}, data=discovery("10.0.0.10")
    )
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_PI][CONF_HOST] == "10.0.0.10"
    await hass.async_block_till_done()

    # At the same address nothing changes
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_ZEROCONF}, data=discovery("10.0.0.10")
    )
    assert result["reason"] == "already_configured"


async def test_reconfigure_pi(hass: HomeAssistant, fake_transport) -> None:
    entry = pi_entry(hass)
    result = await entry.start_reconfigure_flow(hass)
    assert result["reason"] == "pi_reconfigure"


# --- entities


async def test_emitter_and_receiver(hass: HomeAssistant, fake_transport) -> None:
    entry = pi_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    transport = FakeTransport.last
    component = hass.data[DATA_COMPONENT]
    emitter = component.get_entity("infrared.raspberry_pi_pi_local_ir_emitter")
    receiver = component.get_entity("infrared.raspberry_pi_pi_local_ir_receiver")
    assert emitter is not None and receiver is not None
    menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert menu["menu_options"] == ["add_remote", "raspberry_pi"]
    assert menu["description_placeholders"] == {
        "emitters": "- Raspberry Pi pi.local IR emitter (Raspberry Pi)",
        "receivers": "- Raspberry Pi pi.local IR receiver (Raspberry Pi)",
    }
    hass.config_entries.flow.async_abort(menu["flow_id"])

    command = IrlingoCommand(NEC, 38000)
    command.repeat_count = 1
    await emitter.async_send_command_internal(command)
    assert transport.sent == [(38000, NEC), (38000, NEC)]
    with pytest.raises(HomeAssistantError, match="Cannot open"):
        await emitter.async_send_command(IrlingoCommand(NEC, 1))

    signals: list[InfraredReceivedSignal] = []
    receiver.async_subscribe_received_signal(signals.append)
    for line in ("", "not json", json.dumps({"timings": NEC, "measured_frequency": 37950})):
        transport.lines.put_nowait(line + "\n")
    await hass.async_block_till_done()
    for _ in range(10):
        await asyncio.sleep(0)
    assert signals == [InfraredReceivedSignal(NEC, modulation=37950)]
    assert hass.states.get("infrared.raspberry_pi_pi_local_ir_receiver").state not in ("unavailable", "unknown")

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert transport.closed


async def test_one_stream_after_a_rename(hass: HomeAssistant, fake_transport) -> None:
    """Placing the Pi in an area renames its entities, which Home Assistant
    removes and adds again: the receiver keeps one stream, not one more each
    time, which would also give every code twice."""
    entry = pi_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    transport = FakeTransport.last
    assert transport.receiving == 1
    registry = er.async_get(hass)
    registry.async_update_entity(
        "infrared.raspberry_pi_pi_local_ir_receiver", new_entity_id="infrared.stue_raspberry_pi_ir_receiver"
    )
    await hass.async_block_till_done()
    for _ in range(10):
        await asyncio.sleep(0)
    assert transport.receiving == 1
    signals: list[InfraredReceivedSignal] = []
    hass.data[DATA_COMPONENT].get_entity("infrared.stue_raspberry_pi_ir_receiver").async_subscribe_received_signal(
        signals.append
    )
    transport.lines.put_nowait(json.dumps({"timings": NEC}) + "\n")
    for _ in range(10):
        await asyncio.sleep(0)
    assert len(signals) == 1
    await hass.config_entries.async_unload(entry.entry_id)


async def test_certificate_kept(hass: HomeAssistant, fake_transport) -> None:
    """A Pi added before irlingo --serve had HTTPS keeps its certificate at
    the first connection, as SSH keeps the host key."""
    entry = pi_entry(hass)
    assert CONF_FINGERPRINT not in entry.data[CONF_PI]
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.data[CONF_PI][CONF_FINGERPRINT] == "AA:BB"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_receiver_reconnects(hass: HomeAssistant, fake_transport, monkeypatch) -> None:
    monkeypatch.setattr(infrared, "RETRY", 0)
    entry = pi_entry(hass, SSH)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.data[CONF_PI][CONF_HOST_KEY] == "ssh-ed25519 AAAAseen"  # kept at the first connection
    transport = FakeTransport.last
    state = "infrared.raspberry_pi_pi_local_ir_receiver"
    transport.lines.put_nowait(PiError("connection lost"))
    for _ in range(10):
        await asyncio.sleep(0)
    assert hass.states.get(state).state == "unavailable"
    transport.lines.put_nowait(None)  # the stream ends, and is opened again
    transport.lines.put_nowait(json.dumps({"timings": NEC}))
    for _ in range(20):
        await asyncio.sleep(0)
    await hass.async_block_till_done()
    assert hass.states.get(state).state != "unavailable"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_not_ready(hass: HomeAssistant, fake_transport) -> None:
    entry = pi_entry(hass)
    with patch.object(FakeTransport, "version", side_effect=PiError("no route to host")):
        await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


# --- transports against servers on 127.0.0.1


def test_received_lines() -> None:
    assert raspberry_pi.received('{"timings": [1, -2, 3]}\n') == ([1, -2, 3], None)
    assert raspberry_pi.received('{"timings": [1], "measured_frequency": 38000.0}') == ([1], 38000)
    for line in ("", "\n", "{", '{"timings": "x"}', "[]"):
        assert raspberry_pi.received(line) is None
    assert raspberry_pi.send_command(38000, [9000, -4500, 560]) == "irlingo --send-raw 38000 9000,-4500,560"


@pytest.fixture(scope="module")
def certificate(tmp_path_factory) -> tuple[ssl.SSLContext, str]:
    """A self-signed certificate like irlingo --serve's, made the same way,
    as a server's TLS context, and its fingerprint."""
    folder = tmp_path_factory.mktemp("serve")
    key, crt = folder / "serve.key", folder / "serve.crt"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
         "-days", "1", "-subj", "/CN=irlingo", "-keyout", str(key), "-out", str(crt)],
        check=True, capture_output=True,
    )  # fmt: skip
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(crt, key)
    return context, raspberry_pi.fingerprint(ssl.PEM_cert_to_DER_cert(crt.read_text()))


async def serve_app(aiohttp_server, context: ssl.SSLContext | None, token: str = "secret"):
    sent: list[dict] = []

    def authorized(request: web.Request) -> bool:
        return request.headers.get("Authorization") == f"Bearer {token}"

    async def version(request: web.Request) -> web.Response:
        if not authorized(request):
            return web.json_response({"error": "a token is needed"}, status=401)
        return web.json_response({"version": "4.0.0"})

    async def send(request: web.Request) -> web.Response:
        body = await request.json()
        if body["frequency"] == 1:
            return web.json_response({"error": "Cannot open /dev/lirc0"}, status=500)
        if body["frequency"] == 2:
            return web.Response(status=500, text="")
        sent.append(body)
        return web.Response(status=204)

    async def receive(request: web.Request) -> web.StreamResponse:
        if not authorized(request):
            return web.Response(status=401)
        response = web.StreamResponse()
        await response.prepare(request)
        await response.write(b"\n" + json.dumps({"timings": NEC}).encode() + b"\n")
        return response

    app = web.Application()
    app.router.add_get("/version", version)
    app.router.add_post("/send", send)
    app.router.add_get("/receive", receive)
    return await aiohttp_server(app, ssl=context), sent


@pytest.mark.usefixtures("socket_enabled")
async def test_serve_transport(aiohttp_server, certificate) -> None:
    context, served = certificate
    server, sent = await serve_app(aiohttp_server, context)
    data = {CONF_HOST: "127.0.0.1", CONF_PORT: server.port, CONF_TOKEN: "secret"}
    async with ClientSession() as session:
        transport = ServeTransport(data, session)
        assert transport.fingerprint is None
        assert await transport.version() == "4.0.0"
        assert transport.fingerprint == served  # kept at the first connection
        await transport.send(38000, NEC)
        assert sent == [{"frequency": 38000, "timings": NEC}]
        with pytest.raises(PiError, match="Cannot open /dev/lirc0"):
            await transport.send(1, NEC)
        with pytest.raises(PiError, match="Internal Server Error"):
            await transport.send(2, NEC)
        assert [line async for line in transport.receive()] == ["\n", json.dumps({"timings": NEC}) + "\n"]
        await transport.close()

        wrong = ServeTransport(data | {CONF_TOKEN: "wrong"}, session)
        with pytest.raises(PiError, match="refused the token"):
            await wrong.version()
        with pytest.raises(PiError, match="answered 401"):
            [line async for line in wrong.receive()]
        gone = ServeTransport(data | {CONF_PORT: 1}, session)
        with pytest.raises(PiError, match="cannot reach"):
            await gone.version()
        with pytest.raises(PiError, match="cannot reach"):
            [line async for line in gone.receive()]

        pinned = ServeTransport(data | {CONF_FINGERPRINT: served}, session)
        assert await pinned.version() == "4.0.0"
        assert [line async for line in pinned.receive()][-1] == json.dumps({"timings": NEC}) + "\n"
        other = ServeTransport(data | {CONF_FINGERPRINT: "00:" * 31 + "00"}, session)
        with pytest.raises(PiError, match="not the one kept"):
            await other.version()
        with pytest.raises(PiError, match="not the one kept"):
            [line async for line in other.receive()]


@pytest.mark.usefixtures("socket_enabled")
async def test_serve_transport_needs_https(aiohttp_server) -> None:
    """A server without TLS, like irlingo --serve before 4.0.3, is not talked to."""
    server, _ = await serve_app(aiohttp_server, None)
    async with ClientSession() as session:
        transport = ServeTransport({CONF_HOST: "127.0.0.1", CONF_PORT: server.port, CONF_TOKEN: "secret"}, session)
        with pytest.raises(PiError, match="cannot reach"):
            await transport.version()
        with pytest.raises(PiError, match="cannot reach"):
            [line async for line in transport.receive()]


class IrlingoOnPi(asyncssh.SSHServer):
    """An SSH server running the commands irlingo --ssh allows."""

    def __init__(self, authorized: asyncssh.SSHAuthorizedKeys) -> None:
        self._authorized = authorized

    def begin_auth(self, username: str) -> bool:
        return True

    def public_key_auth_supported(self) -> bool:
        return True

    def validate_public_key(self, username: str, key: asyncssh.SSHKey) -> bool:
        return username == "pi" and bool(self._authorized.validate(key, "127.0.0.1", "127.0.0.1"))


async def irlingo_process(process: asyncssh.SSHServerProcess) -> None:
    command = process.command or ""
    if command == "irlingo --version":
        process.stdout.write("irlingo 4.0.0\n")
        process.exit(0)
    elif command.startswith("irlingo --send-raw 1 "):
        process.stderr.write("Cannot open /dev/lirc0\n")
        process.exit(1)
    elif command.startswith("irlingo --send-raw "):
        IrlingoOnPi.sent.append(command)
        process.exit(0)
    elif command == "irlingo --receive":
        process.stdout.write(json.dumps({"timings": NEC}) + "\n")
        process.exit(0)
    else:
        process.exit(1)


@pytest.mark.usefixtures("socket_enabled")
async def test_ssh_transport() -> None:
    private_key, line = raspberry_pi.ssh_key()
    authorized = asyncssh.import_authorized_keys(line)
    host_key = asyncssh.generate_private_key("ssh-ed25519")
    IrlingoOnPi.sent = []
    server = await asyncssh.listen(
        "127.0.0.1",
        0,
        server_host_keys=[host_key],
        server_factory=lambda: IrlingoOnPi(authorized),
        process_factory=irlingo_process,
    )
    port = server.sockets[0].getsockname()[1]
    data = {CONF_HOST: "127.0.0.1", CONF_PORT: port, CONF_USERNAME: "pi", CONF_PRIVATE_KEY: private_key}
    try:
        transport = SshTransport(data)
        assert await transport.version() == "4.0.0"
        assert transport.host_key == host_key.export_public_key().decode().strip()
        await transport.send(38000, NEC)
        assert IrlingoOnPi.sent == ["irlingo --send-raw 38000 9000,-4500,560,-560,560,-1690,560"]
        with pytest.raises(PiError, match="Cannot open /dev/lirc0"):
            await transport.send(1, NEC)
        assert [line async for line in transport.receive()] == [json.dumps({"timings": NEC}) + "\n"]
        await transport.close()

        # The host key seen first is kept: another one is refused
        pinned = SshTransport(data | {CONF_HOST_KEY: transport.host_key})
        assert await pinned.version() == "4.0.0"
        await pinned.close()
        other = asyncssh.generate_private_key("ssh-ed25519").export_public_key().decode()
        with pytest.raises(PiError, match="cannot connect"):
            await SshTransport(data | {CONF_HOST_KEY: other}).version()
        # Another user is not let in
        with pytest.raises(PiError, match="cannot connect"):
            await SshTransport(data | {CONF_USERNAME: "root"}).version()
    finally:
        server.close()
        await server.wait_closed()
