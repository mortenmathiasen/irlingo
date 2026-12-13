"""Fixtures for the irlingo integration's tests: fake infrared emitters and a
fake infrared receiver."""

from pathlib import Path
import sys

from homeassistant.components.infrared import (
    InfraredCommand,
    InfraredEmitterEntity,
    InfraredReceivedSignal,
    InfraredReceiverEntity,
)
from homeassistant.components.infrared.const import DATA_COMPONENT
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest

# custom_components/ of this repository
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load the integration from custom_components/."""
    return


@pytest.fixture(autouse=True)
def no_share_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    """The sharing dialog goes on at once after opening the form."""
    from custom_components.irlingo import options_flow  # noqa: PLC0415

    monkeypatch.setattr(options_flow, "SHARE_OPEN_DELAY", 0)


class FakeEmitter(InfraredEmitterEntity):
    """An infrared emitter recording the commands it is asked to send."""

    _attr_name = "Fake emitter"
    _attr_unique_id = "fake_emitter"

    def __init__(self, name: str = "Fake emitter") -> None:
        """No commands sent yet."""
        self.commands: list[InfraredCommand] = []
        self._attr_name = name
        self._attr_unique_id = name.lower().replace(" ", "_")

    async def async_send_command(self, command: InfraredCommand) -> None:
        """Record the command."""
        self.commands.append(command)


@pytest.fixture
async def emitter(hass: HomeAssistant) -> FakeEmitter:
    """An infrared emitter, infrared.fake_emitter."""
    assert await async_setup_component(hass, "infrared", {})
    entity = FakeEmitter()
    await hass.data[DATA_COMPONENT].async_add_entities([entity])
    await hass.async_block_till_done()
    assert entity.entity_id == "infrared.fake_emitter"
    return entity


@pytest.fixture
async def second_emitter(hass: HomeAssistant, emitter: FakeEmitter) -> FakeEmitter:
    """Another infrared emitter, infrared.other_emitter."""
    entity = FakeEmitter("Other emitter")
    await hass.data[DATA_COMPONENT].async_add_entities([entity])
    await hass.async_block_till_done()
    assert entity.entity_id == "infrared.other_emitter"
    return entity


class FakeReceiver(InfraredReceiverEntity):
    """An infrared receiver that receives the codes a test gives it."""

    _attr_name = "Fake receiver"
    _attr_unique_id = "fake_receiver"

    def receive(self, timings: list[int]) -> None:
        """Receive a code: marks positive, spaces negative, in µs."""
        self._handle_received_signal(InfraredReceivedSignal(timings=timings))


@pytest.fixture
async def receiver(hass: HomeAssistant, emitter: FakeEmitter) -> FakeReceiver:
    """An infrared receiver, infrared.fake_receiver, next to the emitter."""
    entity = FakeReceiver()
    await hass.data[DATA_COMPONENT].async_add_entities([entity])
    await hass.async_block_till_done()
    assert entity.entity_id == "infrared.fake_receiver"
    return entity
