"""A Raspberry Pi with irlingo as Home Assistant's infrared emitter and
receiver: codes sent with `irlingo --send-raw`, codes received from
`irlingo --receive`, over SSH or from `irlingo --serve` on the local network.

Over SSH, Home Assistant's key is restricted on the Pi to `irlingo --ssh`,
which lets through only those two commands and `--version`. `irlingo --serve`
takes a token, made on the Pi at its first start.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Sequence
import json
import logging
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

CONF_PI = "raspberry_pi"
CONF_TRANSPORT = "transport"
CONF_HOST = "host"
CONF_PORT = "port"
CONF_USERNAME = "username"
CONF_PRIVATE_KEY = "private_key"
CONF_HOST_KEY = "host_key"
CONF_TOKEN = "token"
SSH = "ssh"
SERVE = "serve"
SSH_PORT = 22
SERVE_PORT = 8237
# Seconds a connection may take, and a command or request
TIMEOUT = 15
# The empty lines `irlingo --serve` sends on a quiet stream come this often;
# a stream quiet for longer is gone
READ_TIMEOUT = 90


class PiError(Exception):
    """The Pi cannot be reached, or irlingo on it failed."""


def received(line: str) -> tuple[list[int], int | None] | None:
    """The timings and the carrier measured (Hz, if any) of a line printed by
    `irlingo --receive`, or None for an empty or unreadable line."""
    line = line.strip()
    if not line:
        return None
    try:
        data = json.loads(line)
        timings = [int(value) for value in data["timings"]]
    except (ValueError, KeyError, TypeError):
        _LOGGER.debug("Unreadable line from irlingo --receive: %s", line)
        return None
    frequency = data.get("measured_frequency")
    return timings, int(frequency) if isinstance(frequency, (int, float)) else None


def send_command(frequency: int, timings: Sequence[int]) -> str:
    """The irlingo command sending a code."""
    return f"irlingo --send-raw {int(frequency)} {','.join(str(int(t)) for t in timings)}"


class PiTransport(ABC):
    """How Home Assistant talks to irlingo on a Pi."""

    @abstractmethod
    async def version(self) -> str:
        """irlingo's version on the Pi; raises PiError."""

    @abstractmethod
    async def send(self, frequency: int, timings: Sequence[int]) -> None:
        """Send a code; raises PiError."""

    @abstractmethod
    def receive(self) -> AsyncIterator[str]:
        """The lines of `irlingo --receive`, until the connection ends;
        raises PiError."""

    async def close(self) -> None:  # noqa: B027 - nothing to close by default
        """Close the connection, if one is open."""


def ssh_key() -> tuple[str, str]:
    """A new key for Home Assistant: the private key, and the line for the
    Pi's ~/.ssh/authorized_keys, restricted to irlingo."""
    import asyncssh  # noqa: PLC0415

    key = asyncssh.generate_private_key("ssh-ed25519", comment="home-assistant-irlingo")
    public = key.export_public_key().decode().strip()
    options = 'command="irlingo --ssh",no-port-forwarding,no-X11-forwarding,no-agent-forwarding,no-pty'
    return key.export_private_key().decode(), f"{options} {public}"


class SshTransport(PiTransport):
    """irlingo over one SSH connection, kept open. The host key seen first is
    kept, and the connection refused when it changes."""

    def __init__(self, data: dict[str, Any]) -> None:
        self._data = data
        self._connection: Any = None
        self.host_key: str | None = data.get(CONF_HOST_KEY)

    async def _connect(self) -> Any:
        import asyncssh  # noqa: PLC0415

        if self._connection is not None:
            return self._connection
        key = asyncssh.import_private_key(self._data[CONF_PRIVATE_KEY])
        if self.host_key:
            known_hosts: Any = ([asyncssh.import_public_key(self.host_key)], [], [])
        else:
            known_hosts = None  # the first connection: the host key is kept
        try:
            self._connection = await asyncssh.connect(
                self._data[CONF_HOST],
                port=self._data.get(CONF_PORT, SSH_PORT),
                username=self._data[CONF_USERNAME],
                client_keys=[key],
                agent_path=None,  # only Home Assistant's own key
                config=(),  # no ~/.ssh/config
                known_hosts=known_hosts,
                connect_timeout=TIMEOUT,
                keepalive_interval=30,
            )
        except (OSError, asyncssh.Error) as err:
            raise PiError(f"cannot connect to {self._data[CONF_HOST]} by SSH: {err}") from err
        if not self.host_key:
            server_key = self._connection.get_server_host_key()
            if server_key is not None:
                self.host_key = server_key.export_public_key().decode().strip()
        return self._connection

    async def _run(self, command: str) -> str:
        import asyncssh  # noqa: PLC0415

        connection = await self._connect()
        try:
            result = await connection.run(command, timeout=TIMEOUT)
        except (OSError, asyncssh.Error) as err:
            await self.close()
            raise PiError(f"irlingo on {self._data[CONF_HOST]}: {err}") from err
        if result.exit_status:
            raise PiError(f"irlingo on {self._data[CONF_HOST]}: {str(result.stderr or result.stdout).strip()}")
        return str(result.stdout)

    async def version(self) -> str:
        return (await self._run("irlingo --version")).strip().removeprefix("irlingo ")

    async def send(self, frequency: int, timings: Sequence[int]) -> None:
        await self._run(send_command(frequency, timings))

    async def receive(self) -> AsyncIterator[str]:
        import asyncssh  # noqa: PLC0415

        connection = await self._connect()
        try:
            async with connection.create_process("irlingo --receive") as process:
                async for line in process.stdout:
                    yield str(line)
        except (OSError, asyncssh.Error) as err:
            await self.close()
            raise PiError(f"receiving from {self._data[CONF_HOST]}: {err}") from err

    async def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None


class ServeTransport(PiTransport):
    """irlingo --serve over HTTP, with its token."""

    def __init__(self, data: dict[str, Any], session: aiohttp.ClientSession) -> None:
        self._data = data
        self._session = session
        self._base = f"http://{data[CONF_HOST]}:{data.get(CONF_PORT, SERVE_PORT)}"
        self._headers = {"Authorization": f"Bearer {data[CONF_TOKEN]}"}

    async def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        try:
            async with self._session.request(
                method,
                self._base + path,
                json=body,
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=TIMEOUT),
            ) as response:
                text = await response.text()
                if response.status == 401:
                    raise PiError("irlingo --serve refused the token")
                if response.status >= 400:
                    try:
                        message = json.loads(text)["error"]
                    except (ValueError, KeyError, TypeError):
                        message = text or response.reason
                    raise PiError(f"irlingo on {self._data[CONF_HOST]}: {message}")
                return json.loads(text) if text else None
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise PiError(f"cannot reach irlingo --serve at {self._base}: {err}") from err

    async def version(self) -> str:
        return str((await self._request("GET", "/version") or {}).get("version", ""))

    async def send(self, frequency: int, timings: Sequence[int]) -> None:
        await self._request("POST", "/send", {"frequency": int(frequency), "timings": [int(t) for t in timings]})

    async def receive(self) -> AsyncIterator[str]:
        try:
            async with self._session.get(
                self._base + "/receive",
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=TIMEOUT, sock_read=READ_TIMEOUT),
            ) as response:
                if response.status != 200:
                    raise PiError(f"irlingo --serve answered {response.status} to /receive")
                async for line in response.content:
                    yield line.decode(errors="replace")
        except (aiohttp.ClientError, TimeoutError) as err:
            raise PiError(f"receiving from {self._base}: {err}") from err
