"""The irlingo integration: config flow and entities, with a fake emitter."""

from homeassistant.components.climate import HVACMode
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant, State
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, mock_restore_cache

from custom_components.irlingo.const import CONF_INFRARED_EMITTER_ENTITY_ID, CONF_REMOTE, DOMAIN
from custom_components.irlingo.remotes import load_remote

EMITTER = "infrared.fake_emitter"


async def add_remote(hass: HomeAssistant, remote: str, title: str) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=title,
        data={CONF_REMOTE: remote, CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def expected_timings(remote: str, features: dict[str, str], toggled: bool = False) -> list[int]:
    loaded = load_remote(remote)
    return loaded.timings(loaded.encode(features, toggled))


async def test_flow_without_emitters(hass: HomeAssistant) -> None:
    """Without an infrared emitter there is nothing to send through."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_infrared_emitters"


async def test_flow(hass: HomeAssistant, emitter) -> None:
    """Manufacturer, then remote, emitter and name."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"manufacturer": "sony"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "remote"

    with pytest.raises(InvalidData):  # not one of the manufacturer's remotes
        await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_REMOTE: "sony/not-a-remote", CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER},
        )

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_REMOTE: "sony/RM-ED011", CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER, "name": "Living room TV"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Living room TV"
    assert result["data"] == {CONF_REMOTE: "sony/RM-ED011", CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}


async def test_tv_buttons_and_remote(hass: HomeAssistant, emitter) -> None:
    """A TV remote: a button per key, and remote.send_command."""
    entry = await add_remote(hass, "sony/RM-ED011", "TV")
    registry = er.async_get(hass)
    buttons = [e for e in er.async_entries_for_config_entry(registry, entry.entry_id) if e.domain == "button"]
    assert len(buttons) == 32
    power = registry.async_get_entity_id("button", DOMAIN, f"{entry.entry_id}_key_KEY_POWER")
    assert power is not None

    await hass.services.async_call("button", "press", {"entity_id": power}, blocking=True)
    assert len(emitter.commands) == 1
    assert emitter.commands[0].modulation == 40000
    assert emitter.commands[0].get_raw_timings() == expected_timings("sony/RM-ED011", {"key": "KEY_POWER"})

    await hass.services.async_call(
        "remote",
        "send_command",
        {"entity_id": "remote.tv_remote", "command": ["KEY_POWER", "key=KEY_AUDIO"], "delay_secs": 0},
        blocking=True,
    )
    assert len(emitter.commands) == 3
    assert emitter.commands[2].get_raw_timings() == expected_timings("sony/RM-ED011", {"key": "KEY_AUDIO"})

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "remote", "send_command", {"entity_id": "remote.tv_remote", "command": "KEY_NOPE"}, blocking=True
        )

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_air_conditioner(hass: HomeAssistant, emitter) -> None:
    """An air conditioner remote with power, mode, temperature and fan features."""
    await add_remote(hass, "daikin/hvac_daikin", "Bedroom AC")
    state = hass.states.get("climate.bedroom_ac")
    assert state is not None
    assert state.state == HVACMode.OFF
    assert set(state.attributes["hvac_modes"]) == {"off", "cool", "heat_cool", "heat", "dry", "fan_only"}
    assert state.attributes["min_temp"] == 18
    assert state.attributes["fan_modes"][0] == "auto"
    assert not emitter.commands  # nothing is sent at start-up

    await hass.services.async_call(
        "climate",
        "set_temperature",
        {"entity_id": "climate.bedroom_ac", "temperature": 23.4, "hvac_mode": "heat"},
        blocking=True,
    )
    assert emitter.commands[-1].get_raw_timings() == expected_timings(
        "daikin/hvac_daikin", {"mode": "HEAT", "power": "ON", "temperature": "23", "fan": "AUTO"}
    )
    state = hass.states.get("climate.bedroom_ac")
    assert state.state == HVACMode.HEAT
    assert state.attributes["temperature"] == 23

    await hass.services.async_call(
        "climate", "set_fan_mode", {"entity_id": "climate.bedroom_ac", "fan_mode": "3"}, blocking=True
    )
    assert emitter.commands[-1].get_raw_timings() == expected_timings(
        "daikin/hvac_daikin", {"mode": "HEAT", "power": "ON", "temperature": "23", "fan": "3"}
    )

    await hass.services.async_call("climate", "turn_off", {"entity_id": "climate.bedroom_ac"}, blocking=True)
    assert emitter.commands[-1].get_raw_timings() == expected_timings(
        "daikin/hvac_daikin", {"power": "OFF", "temperature": "23", "fan": "3"}
    )
    await hass.services.async_call("climate", "turn_on", {"entity_id": "climate.bedroom_ac"}, blocking=True)
    assert hass.states.get("climate.bedroom_ac").state == HVACMode.HEAT
    assert len(emitter.commands) == 4


async def test_toggle_bit(hass: HomeAssistant, emitter) -> None:
    """A remote with a toggle bit sends the other code every other press."""
    remote = "accessmedia/ThinBox"
    loaded = load_remote(remote)
    assert loaded.has_toggle
    key = next(iter(loaded.data["toggle"]["key"]))
    entry = await add_remote(hass, remote, "Box")
    button = er.async_get(hass).async_get_entity_id("button", DOMAIN, f"{entry.entry_id}_key_{key}")
    for _ in range(3):
        await hass.services.async_call("button", "press", {"entity_id": button}, blocking=True)
    sent = [command.get_raw_timings() for command in emitter.commands]
    assert sent[0] == expected_timings(remote, {"key": key}, False)
    assert sent[1] == expected_timings(remote, {"key": key}, True)
    assert sent[2] == sent[0]
    assert sent[0] != sent[1]


async def test_unknown_remote(hass: HomeAssistant, emitter) -> None:
    """A config entry whose remote no longer exists fails to set up."""
    entry = MockConfigEntry(
        domain=DOMAIN, title="Gone", data={CONF_REMOTE: "sony/gone", CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}
    )
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)


async def test_climate_restores_without_sending(hass: HomeAssistant, emitter) -> None:
    """After a restart the last state comes back, and nothing is sent."""
    mock_restore_cache(
        hass,
        [State("climate.bedroom_ac", HVACMode.COOL, {"temperature": 19.6, "fan_mode": "2"})],
    )
    await add_remote(hass, "daikin/hvac_daikin", "Bedroom AC")
    state = hass.states.get("climate.bedroom_ac")
    assert state.state == HVACMode.COOL
    assert state.attributes["temperature"] == 20
    assert state.attributes["fan_mode"] == "2"
    assert not emitter.commands


# The 8/10 °C background heat (frost) mode, recorded from a real Panasonic remote
PANASONIC_FROST_FIRST = "01000000-00000100-00000111-00100000-00000000-00000000-00000000-01100000"
PANASONIC_FROST = {
    "10": "01000000-00000100-00000111-00100000-00000000-10010010-00101000-00000001-10001110-01100000"
    "-00000000-01110000-00000111-00000000-00000000-10000001-00000000-00000000-10010011",
    "8": "01000000-00000100-00000111-00100000-00000000-10010010-00001000-00000001-10001110-01100000"
    "-00000000-01110000-00000111-00000000-00000000-10000001-00000000-00000000-10100011",
}


def panasonic_frost(temperature: str) -> list[int]:
    """The recorded code of the frost mode at 8 or 10 °C, as timings."""
    remote = load_remote("panasonic/hvac_panasonic")
    return remote.timings(f"H-{PANASONIC_FROST_FIRST}-WH-{PANASONIC_FROST[temperature]}-0")


@pytest.mark.parametrize("temperature", ["8", "10"])
async def test_panasonic_frost_mode(hass: HomeAssistant, emitter, temperature: str) -> None:
    """Heat at 8 or 10 °C, however a card or an automation asks for it, sends
    exactly the code recorded from the remote, at its measured carrier."""
    await add_remote(hass, "panasonic/hvac_panasonic", "Heat pump")
    entity = "climate.heat_pump"
    recorded = panasonic_frost(temperature)
    other = panasonic_frost("8" if temperature == "10" else "10")

    async def call(domain: str, service: str, data: dict) -> list[int]:
        sent = len(emitter.commands)
        await hass.services.async_call(domain, service, data, blocking=True)
        assert len(emitter.commands) == sent + 1
        assert emitter.commands[-1].modulation == 36700
        return emitter.commands[-1].get_raw_timings()

    # The automation: heat and temperature in one call, from off
    assert (
        await call(
            "climate", "set_temperature", {"entity_id": entity, "hvac_mode": "heat", "temperature": int(temperature)}
        )
        == recorded
    )
    # The automation's fan step and a card's fan control, in every fan mode
    for fan_mode in hass.states.get(entity).attributes["fan_modes"]:
        assert await call("climate", "set_fan_mode", {"entity_id": entity, "fan_mode": fan_mode}) == recorded
    # A card: off and on again, and the mode buttons
    await call("climate", "turn_off", {"entity_id": entity})
    assert await call("climate", "turn_on", {"entity_id": entity}) == recorded
    await call("climate", "set_hvac_mode", {"entity_id": entity, "hvac_mode": "cool"})
    assert await call("climate", "set_hvac_mode", {"entity_id": entity, "hvac_mode": "heat"}) == recorded
    # A card's temperature arrows: from 20 °C down, and a value it rounds
    await call("climate", "set_temperature", {"entity_id": entity, "temperature": 20})
    assert await call("climate", "set_temperature", {"entity_id": entity, "temperature": int(temperature)}) == recorded
    assert (
        await call("climate", "set_temperature", {"entity_id": entity, "temperature": int(temperature) + 0.4})
        == recorded
    )
    state = hass.states.get(entity)
    assert state.state == HVACMode.HEAT
    assert state.attributes["temperature"] == int(temperature)

    # remote.send_command, as the automation sends it, and with other values
    remote = "remote.heat_pump_remote"
    for command in (
        f"mode=HEAT temperature={temperature} option={temperature}",
        f"mode=HEAT temperature={temperature}",
        f"option={temperature}",
        f"mode=HEAT temperature=20 option={temperature}",
        f"mode=HEAT temperature={temperature} fan=SLOW updown=LOW leftright=LEFT option=QUIET",
    ):
        assert await call("remote", "send_command", {"entity_id": remote, "command": command}) == recorded, command
    # The other frost temperature is not sent by mistake
    assert recorded != other
    # The card shows what the frost code holds: heat, the temperature, fan VERYFAST
    state = hass.states.get(entity)
    assert (state.state, state.attributes["temperature"], state.attributes["fan_mode"]) == (
        HVACMode.HEAT,
        int(temperature),
        "VERYFAST",
    )
    # Other temperatures still send ordinary heat
    await call("climate", "set_temperature", {"entity_id": entity, "temperature": 16})
    assert emitter.commands[-1].get_raw_timings() not in (recorded, other)


async def test_climate_follows_remote_commands(hass: HomeAssistant, emitter) -> None:
    """The climate entity shows the mode, temperature and fan speed of the last
    code sent, also when it is sent with remote.send_command."""
    await add_remote(hass, "panasonic/hvac_panasonic", "Heat pump")
    entity = "climate.heat_pump"

    async def send(command: str) -> tuple:
        await hass.services.async_call(
            "remote", "send_command", {"entity_id": "remote.heat_pump_remote", "command": command}, blocking=True
        )
        state = hass.states.get(entity)
        return state.state, state.attributes["temperature"], state.attributes["fan_mode"]

    assert await send("mode=COOL temperature=23 fan=SLOW") == (HVACMode.COOL, 23, "SLOW")
    assert await send("option=10") == (HVACMode.HEAT, 10, "VERYFAST")
    assert await send("mode=HEAT temperature=8 option=8") == (HVACMode.HEAT, 8, "VERYFAST")
    assert await send("mode=HEAT temperature=20 fan=AUTO") == (HVACMode.HEAT, 20, "auto")
    assert await send("mode=OFF temperature=20") == (HVACMode.OFF, 20, "auto")

    # Asking the card for another fan speed in the frost mode shows the one sent
    await hass.services.async_call(
        "climate", "set_temperature", {"entity_id": entity, "hvac_mode": "heat", "temperature": 10}, blocking=True
    )
    await hass.services.async_call("climate", "set_fan_mode", {"entity_id": entity, "fan_mode": "SLOW"}, blocking=True)
    assert hass.states.get(entity).attributes["fan_mode"] == "VERYFAST"
    # and leaving it sends the fan speed shown
    await hass.services.async_call(
        "climate", "set_temperature", {"entity_id": entity, "temperature": 20}, blocking=True
    )
    assert emitter.commands[-1].get_raw_timings() == expected_timings(
        "panasonic/hvac_panasonic", {"mode": "HEAT", "temperature": "20", "fan": "VERYFAST"}
    )


async def test_climate_steps_over_missing_temperatures(hass: HomeAssistant, emitter) -> None:
    """The Panasonic remote has 8, 10 and 16 to 30 °C: a thermostat card's
    arrows step over 9 and 11 to 15 °C in the direction pressed."""
    await add_remote(hass, "panasonic/hvac_panasonic", "Heat pump")
    entity = "climate.heat_pump"

    async def set_to(temperature: float) -> float:
        await hass.services.async_call(
            "climate", "set_temperature", {"entity_id": entity, "temperature": temperature}, blocking=True
        )
        return hass.states.get(entity).attributes["temperature"]

    assert await set_to(10) == 10
    assert await set_to(11) == 16  # up from 10
    assert await set_to(15) == 10  # down from 16
    assert await set_to(9) == 8  # down from 10
    assert await set_to(9) == 10  # up from 8
    assert await set_to(13) == 16  # up from 10, though 10 is nearer
    assert await set_to(12) == 10  # down from 16
    assert await set_to(10.4) == 10  # rounds to the nearest within half a step
    assert await set_to(22.4) == 22
    assert await set_to(22.6) == 23


async def test_climate_louvres(hass: HomeAssistant, emitter) -> None:
    """The louvres are swing modes: up/down the swing mode, left/right the
    horizontal one; sent with every code and following the codes sent."""
    await add_remote(hass, "panasonic/hvac_panasonic", "Heat pump")
    entity = "climate.heat_pump"
    state = hass.states.get(entity)
    assert state.attributes["swing_modes"] == ["auto", "VERYLOW", "LOW", "MIDDLE", "HIGH", "VERYHIGH"]
    assert state.attributes["swing_horizontal_modes"] == ["auto", "VERYLEFT", "LEFT", "MIDDLE", "RIGHT", "VERYRIGHT"]
    assert (state.attributes["swing_mode"], state.attributes["swing_horizontal_mode"]) == ("auto", "auto")

    await hass.services.async_call(
        "climate", "set_temperature", {"entity_id": entity, "hvac_mode": "heat", "temperature": 20}, blocking=True
    )
    await hass.services.async_call(
        "climate", "set_swing_mode", {"entity_id": entity, "swing_mode": "HIGH"}, blocking=True
    )
    assert emitter.commands[-1].get_raw_timings() == expected_timings(
        "panasonic/hvac_panasonic",
        {"mode": "HEAT", "temperature": "20", "fan": "AUTO", "updown": "HIGH", "leftright": "AUTO"},
    )
    await hass.services.async_call(
        "climate", "set_swing_horizontal_mode", {"entity_id": entity, "swing_horizontal_mode": "LEFT"}, blocking=True
    )
    assert emitter.commands[-1].get_raw_timings() == expected_timings(
        "panasonic/hvac_panasonic",
        {"mode": "HEAT", "temperature": "20", "fan": "AUTO", "updown": "HIGH", "leftright": "LEFT"},
    )
    state = hass.states.get(entity)
    assert (state.attributes["swing_mode"], state.attributes["swing_horizontal_mode"]) == ("HIGH", "LEFT")

    # The frost mode sends its recorded louvres, and the card shows them
    await hass.services.async_call(
        "climate", "set_temperature", {"entity_id": entity, "temperature": 10}, blocking=True
    )
    assert emitter.commands[-1].get_raw_timings() == panasonic_frost("10")
    state = hass.states.get(entity)
    assert (state.attributes["swing_mode"], state.attributes["swing_horizontal_mode"]) == ("VERYHIGH", "MIDDLE")

    # remote.send_command moves them too
    await hass.services.async_call(
        "remote",
        "send_command",
        {"entity_id": "remote.heat_pump_remote", "command": "mode=HEAT temperature=22 updown=LOW leftright=RIGHT"},
        blocking=True,
    )
    state = hass.states.get(entity)
    assert (state.attributes["swing_mode"], state.attributes["swing_horizontal_mode"]) == ("LOW", "RIGHT")


async def test_climate_louvres_vertical_horizontal(hass: HomeAssistant, emitter) -> None:
    """Remotes naming the louvres vertical and horizontal get swing modes too."""
    await add_remote(hass, "ivt/hvac_ivt", "Bedroom AC")
    state = hass.states.get("climate.bedroom_ac")
    assert state.attributes["swing_modes"][:2] == ["auto", "SWING"]
    assert state.attributes["swing_horizontal_modes"][:2] == ["auto", "SWING"]
