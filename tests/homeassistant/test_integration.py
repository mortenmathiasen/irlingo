"""The irlingo integration: config flow and entities, with a fake emitter."""

import json
from pathlib import Path

from homeassistant.components.climate import HVACMode
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant, State
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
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
    """Without an infrared emitter there is nothing to send through, but a
    Raspberry Pi can be added as one."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "user"
    assert result["menu_options"] == ["raspberry_pi"]
    assert result["description_placeholders"] == {"emitters": "- none", "receivers": "- none"}


def options(result, field: str) -> list[str]:
    """The values a select field of a flow form offers."""
    selector = next(value for key, value in result["data_schema"].schema.items() if key == field)
    return [option["value"] if isinstance(option, dict) else option for option in selector.config["options"]]


async def test_flow(hass: HomeAssistant, emitter) -> None:
    """Manufacturer, then remote, emitter and name: without filtering by type."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "user"
    assert result["menu_options"] == ["add_remote", "raspberry_pi"]
    assert result["description_placeholders"]["emitters"] == "- Fake emitter"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "add_remote"})
    assert result["step_id"] == "add_remote"
    assert result["menu_options"] == ["manufacturer", "device_type", "identify", "record"]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "manufacturer"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "manufacturer"
    assert "sony" in options(result, "manufacturer")
    assert "panasonic" in options(result, "manufacturer")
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


async def test_flow_by_type(hass: HomeAssistant, emitter) -> None:
    """Filtered by a type of device: the manufacturers and remotes of that type only."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "add_remote"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "device_type"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "device_type"
    assert options(result, "device_type")[:2] == ["climate", "tv"]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"device_type": "climate"})
    assert result["step_id"] == "manufacturer"
    manufacturers = options(result, "manufacturer")
    assert "lg" in manufacturers
    assert "panasonic" in manufacturers
    assert "sony" not in manufacturers
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"manufacturer": "lg"})
    assert result["step_id"] == "remote"
    # irlingo's own, an air conditioner remote from the LIRC database, one
    # from IRremoteESP8266 and those converted from SmartIR
    remotes = options(result, CONF_REMOTE)
    assert remotes[:2] == ["lg/6711A20015N", "lg/hvac_lg"]
    assert "lg/hvac_lg080ec_smartir1065" in remotes
    assert "lg/hvac_lg_ge6711ar2853m" in remotes
    assert all(name.startswith("lg/hvac_") for name in remotes[2:])

    with pytest.raises(InvalidData):  # an LG TV remote is not an air conditioner
        await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_REMOTE: "lg/AKB72915207", CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}
        )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_REMOTE: "lg/hvac_lg", CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_REMOTE: "lg/hvac_lg", CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}


async def test_reconfigure_emitter(hass: HomeAssistant, emitter, second_emitter) -> None:
    """The emitter of a remote can be changed; its entities keep their ids and send through the new one."""
    entry = await add_remote(hass, "sony/RM-ED011", "TV")
    registry = er.async_get(hass)
    power = registry.async_get_entity_id("button", DOMAIN, f"{entry.entry_id}_key_KEY_POWER")

    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_INFRARED_EMITTER_ENTITY_ID: "infrared.other_emitter"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.data == {CONF_REMOTE: "sony/RM-ED011", CONF_INFRARED_EMITTER_ENTITY_ID: "infrared.other_emitter"}

    assert registry.async_get_entity_id("button", DOMAIN, f"{entry.entry_id}_key_KEY_POWER") == power
    await hass.services.async_call("button", "press", {"entity_id": power}, blocking=True)
    assert len(second_emitter.commands) == 1
    assert emitter.commands == []


def card_entities(card: dict) -> list[str]:
    """Every entity a card and the cards in it show."""
    found = [card["entity"]] if "entity" in card else []
    found += [e for e in card.get("entities", []) if isinstance(e, str)]
    for inner in card.get("cards", []):
        found += card_entities(inner)
    return found


async def test_dashboard_card_of_a_tv(hass: HomeAssistant, emitter) -> None:
    """A TV remote's card lays out its keys; every key is on it once, through its button."""
    entry = await add_remote(hass, "sony/RM-ED011", "Living room TV")
    response = await hass.services.async_call(
        DOMAIN, "dashboard_card", {"config_entry_id": entry.entry_id}, blocking=True, return_response=True
    )
    card = response
    assert card["type"] == "vertical-stack"
    assert card["title"] == "Living room TV"
    registry = er.async_get(hass)
    buttons = sorted(
        e.entity_id for e in er.async_entries_for_config_entry(registry, entry.entry_id) if e.domain == "button"
    )
    assert sorted(card_entities(card)) == buttons
    power = registry.async_get_entity_id("button", DOMAIN, f"{entry.entry_id}_key_KEY_POWER")
    first = card["cards"][0]["cards"][0]
    assert first["entity"] == power
    digits = next(grid for grid in card["cards"] if grid.get("cards") and grid["cards"][0].get("name") == "1")
    assert [b.get("show_name") for b in digits["cards"] if "entity" in b] == [False] * 10
    assert first["tap_action"] == {
        "action": "perform-action",
        "perform_action": "button.press",
        "target": {"entity_id": power},
    }


async def test_dashboard_card_of_an_air_conditioner(hass: HomeAssistant, emitter) -> None:
    """An air conditioner's card is a thermostat with its modes and fan speeds."""
    entry = await add_remote(hass, "panasonic/hvac_panasonic", "Heat pump")
    response = await hass.services.async_call(
        DOMAIN, "dashboard_card", {"config_entry_id": entry.entry_id}, blocking=True, return_response=True
    )
    climate = er.async_get(hass).async_get_entity_id("climate", DOMAIN, entry.entry_id)
    card = response
    assert card["type"] == "thermostat"
    assert card["entity"] == climate
    assert card["features"][0]["type"] == "climate-hvac-modes"
    assert "heat" in card["features"][0]["hvac_modes"]
    assert card["features"][1] == {"type": "climate-fan-modes", "style": "dropdown"}


async def test_dashboard_card_of_no_remote(hass: HomeAssistant, emitter) -> None:
    """Only an irlingo remote has a card."""
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "dashboard_card", {"config_entry_id": "nope"}, blocking=True, return_response=True
        )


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


async def test_climate_swing(hass: HomeAssistant, emitter) -> None:
    """A remote's vertical and horizontal features are the swing modes, sent
    with every code once chosen; until then the remote's own value."""
    await add_remote(hass, "daikin/hvac_daikin", "Bedroom AC")
    entity = "climate.bedroom_ac"
    state = hass.states.get(entity)
    remote = load_remote("daikin/hvac_daikin")
    assert state.attributes["swing_modes"] == list(remote.features["vertical"])
    assert state.attributes["swing_horizontal_modes"] == list(remote.features["horizontal"])

    await hass.services.async_call(
        "climate", "set_hvac_mode", {"entity_id": entity, "hvac_mode": "cool"}, blocking=True
    )
    temperature = str(int(hass.states.get(entity).attributes["temperature"]))
    base = {"mode": "COOL", "power": "ON", "temperature": temperature, "fan": "AUTO"}
    assert emitter.commands[-1].get_raw_timings() == expected_timings("daikin/hvac_daikin", base)

    await hass.services.async_call(
        "climate", "set_swing_mode", {"entity_id": entity, "swing_mode": "SWING"}, blocking=True
    )
    assert emitter.commands[-1].get_raw_timings() == expected_timings(
        "daikin/hvac_daikin", {**base, "vertical": "SWING"}
    )
    await hass.services.async_call(
        "climate", "set_swing_horizontal_mode", {"entity_id": entity, "swing_horizontal_mode": "LEFT"}, blocking=True
    )
    await hass.services.async_call(
        "climate", "set_temperature", {"entity_id": entity, "temperature": 24}, blocking=True
    )
    assert emitter.commands[-1].get_raw_timings() == expected_timings(
        "daikin/hvac_daikin", {**base, "temperature": "24", "vertical": "SWING", "horizontal": "LEFT"}
    )
    state = hass.states.get(entity)
    assert state.attributes["swing_mode"] == "SWING"
    assert state.attributes["swing_horizontal_mode"] == "LEFT"


async def test_climate_swing_restored(hass: HomeAssistant, emitter) -> None:
    """The swing modes are restored after a restart, without sending."""
    mock_restore_cache(
        hass,
        [
            State(
                "climate.bedroom_ac",
                "cool",
                {"temperature": 22, "fan_mode": "auto", "swing_mode": "UP", "swing_horizontal_mode": "RIGHT"},
            )
        ],
    )
    await add_remote(hass, "daikin/hvac_daikin", "Bedroom AC")
    state = hass.states.get("climate.bedroom_ac")
    assert state.attributes["swing_mode"] == "UP"
    assert state.attributes["swing_horizontal_mode"] == "RIGHT"
    assert not emitter.commands


async def test_climate_swing_named_and_toggled(hass: HomeAssistant, emitter) -> None:
    """Swing values Home Assistant names (OFF, BOTH) are its own; a swing that
    toggles (KEEP, TOGGLE) is no swing mode, as it would toggle with every code."""
    await add_remote(hass, "daikin/hvac_daikin_brc", "Office AC")
    assert hass.states.get("climate.office_ac").attributes["swing_modes"] == ["off", "both"]
    await add_remote(hass, "midea/hvac_midea_coolix", "Kitchen AC")
    assert "swing_modes" not in hass.states.get("climate.kitchen_ac").attributes
    # Panasonic's vanes, by the common names (its updown and leftright set the same bits)
    await add_remote(hass, "panasonic/hvac_panasonic", "Heat pump")
    state = hass.states.get("climate.heat_pump")
    assert state.attributes["swing_modes"] == ["AUTO", "UP", "MUP", "MIDDLE", "MDOWN", "DOWN"]
    assert state.attributes["swing_horizontal_modes"] == ["AUTO", "LEFT", "MLEFT", "MIDDLE", "MRIGHT", "RIGHT"]
    assert state.attributes["swing_mode"] == "AUTO"


async def test_toggle_buttons(hass: HomeAssistant, emitter) -> None:
    """A button of the remote that toggles (KEEP, TOGGLE), e.g. Coolix's
    swing, is a button entity: it sends the thermostat's settings with the
    button pressed; without a thermostat, the remote's template with it."""
    await add_remote(hass, "midea/hvac_midea_coolix", "Kitchen AC")
    await hass.services.async_call(
        "climate", "set_temperature", {"entity_id": "climate.kitchen_ac", "temperature": 25}, blocking=True
    )
    await hass.services.async_call(
        "climate", "set_hvac_mode", {"entity_id": "climate.kitchen_ac", "hvac_mode": "heat"}, blocking=True
    )
    await hass.services.async_call("button", "press", {"entity_id": "button.kitchen_ac_swing"}, blocking=True)
    remote = "midea/hvac_midea_coolix"
    device = hass.config_entries.async_entries(DOMAIN)[-1].runtime_data
    settings = device.settings()
    assert (settings["mode"], settings["temperature"]) == ("HEAT", "25")
    assert emitter.commands[-1].get_raw_timings() == expected_timings(remote, {**settings, "swing": "TOGGLE"})
    # The settings themselves are sent without the button
    assert emitter.commands[-2].get_raw_timings() == expected_timings(remote, settings)
    # The button's code leaves the thermostat as it was
    assert hass.states.get("climate.kitchen_ac").state == "heat"
    # Without its thermostat, the button sends the template with it
    device.settings = None
    await hass.services.async_call("button", "press", {"entity_id": "button.kitchen_ac_swing"}, blocking=True)
    assert emitter.commands[-1].get_raw_timings() == expected_timings(remote, {"swing": "TOGGLE"})


def own_remote(hass: HomeAssistant, name: str, change) -> str:
    """A remote of the user's own: Whynter's, changed by change(data)."""
    data = json.loads((Path(__file__).resolve().parents[2] / "conf/remotes/whynter/hvac_whynter.json").read_text())
    data.pop("tests")
    change(data)
    path = Path(hass.config.config_dir) / "irlingo" / "remotes" / "test" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    return f"test/{name}"


def in_fahrenheit(data: dict) -> None:
    """Whynter's remote with its temperatures in °F."""
    data["temperatureunit"] = "F"
    data["features"]["temperature"] = {
        str(round(int(value) * 9 / 5 + 32)): code for value, code in data["features"]["temperature"].items()
    }


async def test_climate_fahrenheit(hass: HomeAssistant, emitter) -> None:
    """A remote with "temperatureunit": "F" has a thermostat in °F, which Home
    Assistant shows in the system's unit; the restored target is converted."""
    mock_restore_cache(hass, [State("climate.porch_ac", "cool", {"temperature": 24})])
    remote = own_remote(hass, "hvac_fahrenheit", in_fahrenheit)
    await add_remote(hass, remote, "Porch AC")
    state = hass.states.get("climate.porch_ac")
    # The tests' system is metric: 61 to 90 °F shown in °C
    assert (state.attributes["min_temp"], state.attributes["max_temp"]) == (16.1, 32.2)
    assert state.attributes["temperature"] == 23.9  # 24 °C restored: 75 °F
    hass.config.units = US_CUSTOMARY_SYSTEM
    await hass.services.async_call(
        "climate", "set_temperature", {"entity_id": "climate.porch_ac", "temperature": 72}, blocking=True
    )
    assert emitter.commands[0].get_raw_timings() == expected_timings(
        remote, {"power": "ON", "mode": "COOL", "temperature": "72"}
    )
    assert hass.states.get("climate.porch_ac").attributes["temperature"] == 72
