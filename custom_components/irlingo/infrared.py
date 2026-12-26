"""The infrared emitter and receiver of a Raspberry Pi with irlingo
(raspberry_pi.py), for every remote and recording in Home Assistant."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import logging

from homeassistant.components.infrared import (
    InfraredCommand,
    InfraredEmitterEntity,
    InfraredReceivedSignal,
    InfraredReceiverEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .raspberry_pi import CONF_HOST, CONF_PI, CONF_TRANSPORT, SSH, PiError, PiTransport, received

_LOGGER = logging.getLogger(__name__)

# Seconds before receiving is tried again after the Pi went away, doubled up
# to the longest
RETRY, LONGEST_RETRY = 5, 300


@dataclass
class PiDevice:
    """A Raspberry Pi config entry's connection to irlingo."""

    transport: PiTransport
    version: str = ""
    tasks: list[asyncio.Task[None]] = field(default_factory=list)


def device_info(entry: ConfigEntry) -> DeviceInfo:
    pi = entry.data[CONF_PI]
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer="Raspberry Pi",
        model=f"irlingo over {'SSH' if pi[CONF_TRANSPORT] == SSH else 'irlingo --serve'}",
        sw_version=entry.runtime_data.version or None,
        configuration_url=None,
    )


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """The Pi's emitter and receiver."""
    async_add_entities([PiEmitter(entry), PiReceiver(entry)])


class PiEmitter(InfraredEmitterEntity):
    """Sends through the Pi's IR LED."""

    _attr_has_entity_name = True
    _attr_translation_key = "emitter"

    def __init__(self, entry: ConfigEntry) -> None:
        self._device: PiDevice = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_emitter"
        self._attr_device_info = device_info(entry)

    async def async_send_command(self, command: InfraredCommand) -> None:
        timings = command.get_raw_timings()
        try:
            for _ in range(command.repeat_count + 1):
                await self._device.transport.send(command.modulation, timings)
        except PiError as err:
            raise HomeAssistantError(str(err)) from err


class PiReceiver(InfraredReceiverEntity):
    """The codes the Pi's IR receiver gets, with the carrier when a TSMP
    receiver measures it (the signal's modulation)."""

    _attr_has_entity_name = True
    _attr_translation_key = "receiver"

    def __init__(self, entry: ConfigEntry) -> None:
        self._entry = entry
        self._device: PiDevice = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_receiver"
        self._attr_device_info = device_info(entry)

    async def async_added_to_hass(self) -> None:
        task = self._entry.async_create_background_task(self.hass, self._listen(), f"irlingo receiver {self.entity_id}")
        self._device.tasks.append(task)
        # Home Assistant removes the entity and adds it again when it is renamed,
        # e.g. placed in an area: one listener, not one more each time
        self.async_on_remove(task.cancel)

    async def _listen(self) -> None:
        """Receive until unloaded, connecting again when the Pi went away."""
        retry = RETRY
        while True:
            try:
                async for line in self._device.transport.receive():
                    if not self.available:
                        self._attr_available = True
                        self.async_write_ha_state()
                    retry = RETRY
                    code = received(line)
                    if code is not None:
                        self._handle_received_signal(InfraredReceivedSignal(code[0], modulation=code[1]))
                reason = "the receiver stopped"
            except PiError as err:
                reason = str(err)
            if self.available:
                _LOGGER.warning("No codes from %s: %s; trying again", self._entry.data[CONF_PI][CONF_HOST], reason)
                self._attr_available = False
                self.async_write_ha_state()
            await asyncio.sleep(retry)
            retry = min(retry * 2, LONGEST_RETRY)
