"""Recording an air conditioner's remote setting by setting, changing it, and
improving one of irlingo's air conditioner remotes with recorded settings."""

import json
from pathlib import Path
import random

from homeassistant.components.climate import (
    ATTR_FAN_MODE,
    ATTR_HVAC_MODE,
    DOMAIN as CLIMATE_DOMAIN,
    SERVICE_SET_TEMPERATURE,
)
from homeassistant.const import ATTR_ENTITY_ID, ATTR_TEMPERATURE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
import pytest
from test_receiver import EMITTER, RECEIVER, start

from custom_components.irlingo import improve, record, remotes, settings
from custom_components.irlingo.const import (
    CONF_INFRARED_EMITTER_ENTITY_ID,
    CONF_INFRARED_RECEIVER_ENTITY_ID,
    CONF_REMOTE,
    DOMAIN,
)
from custom_components.irlingo.encoder import Remote

PANASONIC = "panasonic/hvac_panasonic"
DKE = "panasonic/hvac_panasonic_dke"


def bundled(name: str) -> Remote:
    data = json.loads(remotes.bundled_remote_path(name).read_text())
    data.pop("tests", None)
    return Remote(data, name)


def noisy(timings: list[int], rng: random.Random) -> list[int]:
    """As a receiver reports a code: a few percent off, marks longer."""
    out = []
    for value in timings:
        factor = rng.uniform(0.96, 1.04)
        out.append(int(value * factor) + 40 if value > 0 else -max(50, int(-value * factor) - 40))
    return [*out, -150000]


def sent_as(remote: Remote, state: dict[str, str]) -> list[int]:
    return record.received_settings(remote.timings(remote.encode(state)))


# The plan


def test_plan() -> None:
    temps = settings.temperatures(20, 24, 1)
    assert temps == ["20", "21", "22", "23", "24"]
    assert settings.temperatures(20, 21, 0.5) == ["20", "20.5", "21"]
    states = settings.plan(["HEAT", "COOL", "FAN"], temps, ["AUTO", "LOW"], power=True)
    base = {"power": "ON", "mode": "HEAT", "temperature": "22", "fan": "AUTO"}
    assert states[0] == base
    # one setting changed at a time: modes, temperatures up then down, fans
    assert [s for s in states[1:3]] == [base | {"mode": "COOL"}, base | {"mode": "FAN"}]
    assert [s["temperature"] for s in states[3:7]] == ["23", "24", "21", "20"]
    assert states[7] == base | {"fan": "LOW"}
    # cross-checks of the other modes, and off last
    assert base | {"mode": "COOL", "temperature": "24"} in states
    assert base | {"mode": "FAN", "fan": "LOW"} in states
    assert states[-1] == base | {"power": "OFF"}
    assert len(states) == len({json.dumps(s, sort_keys=True) for s in states})
    without = settings.plan(["COOL", "OFF"], temps, [], power=False)
    assert without[0] == {"mode": "COOL", "temperature": "22"}
    assert without[-1] == {"mode": "OFF", "temperature": "22"}
    assert settings.fans("auto, low ;Medium,, high") == ["AUTO", "LOW", "MEDIUM", "HIGH"]


def test_capture_file() -> None:
    recording = record.SettingsRecording("acme X, recorded", frequency=37000, measured=(36900, 0.33))
    recording.put({"mode": "HEAT", "temperature": "22"}, [9000, 4500, 560])
    recording.put({"mode": "HEAT", "temperature": "22"}, [9000, 4500, 600])  # recorded again
    text = recording.text()
    assert record.is_settings(text)
    assert not record.is_settings('# x\n{"features": {"key": "ON"}, "durations": [1]}\n')
    parsed = record.parse_settings(text)
    assert parsed.states == [({"mode": "HEAT", "temperature": "22"}, [9000, 4500, 600])]
    assert (parsed.header, parsed.frequency, parsed.measured) == ("acme X, recorded", 37000, (36900, 0.33))
    assert record.describe({"mode": "HEAT", "temperature": "22", "fan": "AUTO"}) == "HEAT, 22 °C, fan AUTO"
    assert record.describe({"power": "OFF", "mode": "HEAT"}) == "off"


# Recording a new air conditioner's remote


async def record_panasonic(hass: HomeAssistant, receiver, tmp_path: Path, **form):
    """Record irlingo's Panasonic air conditioner remote, as a receiver
    gets it, as acme/AC: its config entry."""
    hass.config.config_dir = str(tmp_path)
    panasonic = bundled(PANASONIC)
    rng = random.Random(4)
    result = await start(hass, "record")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_INFRARED_RECEIVER_ENTITY_ID: RECEIVER,
            "manufacturer": "acme",
            "model": "AC",
            "device_type": "climate",
        },
    )
    assert result["step_id"] == "record_climate"
    settings_form = {
        "modes": ["heat", "cool", "auto", "fan"],
        "power": False,
        "min_temperature": 16,
        "max_temperature": 30,
        "temperature_step": "1",
        "fans": "AUTO, SLOW, FAST",
    } | form
    result = await hass.config_entries.flow.async_configure(result["flow_id"], settings_form)
    assert result["step_id"] == "record_setting"
    asked = []
    while result["step_id"] == "record_setting":
        placeholders = result["description_placeholders"]
        total = int(placeholders["total"])
        state = settings.plan(
            [m for m in settings.MODES if m.lower() in settings_form["modes"]] + ["OFF"],
            settings.temperatures(16, 30, 1),
            settings.fans(settings_form["fans"]),
            power=False,
        )[int(placeholders["number"]) - 1]
        assert placeholders["state"] == record.describe(state)
        asked.append(state)
        # the receiver gets a code on the way, then the state asked for
        receiver.receive(noisy(panasonic.timings(panasonic.encode(state | {"fan": "VERYFAST"})), rng))
        receiver.receive(noisy(panasonic.timings(panasonic.encode(state)), rng))
        await hass.async_block_till_done()
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert len(asked) == total == 27  # 4 modes, 15 temperatures, 3 fans, 6 cross-checks, off
    assert result["step_id"] == "record_carrier"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"frequency": "37000", "duty_cycle": 50})
    assert result["step_id"] == "remote"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_REMOTE: "acme/AC", CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    return result["result"]


async def test_record_an_air_conditioner(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """The remote recorded state by state becomes a climate entity sending
    what the real remote sends, also for states not recorded."""
    entry = await record_panasonic(hass, receiver, tmp_path)
    saved = json.loads((tmp_path / "irlingo" / "remotes" / "acme" / "AC.json").read_text())
    assert saved["types"] == ["climate"]
    assert list(saved["features"]["mode"]) == ["HEAT", "COOL", "AUTO", "FAN", "OFF"]
    captures = (tmp_path / "irlingo" / "captures" / "acme" / "AC.jsonl").read_text()
    assert record.parse_settings(captures).states[0][0] == {"mode": "HEAT", "temperature": "22", "fan": "AUTO"}

    climate = er.async_get(hass).async_get_entity_id(CLIMATE_DOMAIN, DOMAIN, entry.entry_id)
    assert climate is not None
    assert hass.states.get(climate).attributes["hvac_modes"] == ["heat", "cool", "heat_cool", "fan_only", "off"]
    panasonic = bundled(PANASONIC)
    for mode, temperature, fan, values in (
        ("cool", 25, "FAST", {"mode": "COOL", "temperature": "25", "fan": "FAST"}),
        ("heat", 18, "SLOW", {"mode": "HEAT", "temperature": "18", "fan": "SLOW"}),
        ("heat_cool", 27, "auto", {"mode": "AUTO", "temperature": "27", "fan": "AUTO"}),
    ):
        await hass.services.async_call(
            CLIMATE_DOMAIN,
            SERVICE_SET_TEMPERATURE,
            {ATTR_ENTITY_ID: climate, ATTR_HVAC_MODE: mode, ATTR_TEMPERATURE: temperature},
            blocking=True,
        )
        await hass.services.async_call(
            CLIMATE_DOMAIN, "set_fan_mode", {ATTR_ENTITY_ID: climate, ATTR_FAN_MODE: fan}, blocking=True
        )
        sent = record.received_settings(emitter.commands[-1].get_raw_timings())
        assert record.same_code(sent, sent_as(panasonic, values)), values


async def test_a_code_received_in_part(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """Nothing received, or a code shorter than the first: asked again."""
    hass.config.config_dir = str(tmp_path)
    panasonic = bundled(PANASONIC)
    result = await start(hass, "record")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_INFRARED_RECEIVER_ENTITY_ID: RECEIVER, "manufacturer": "acme", "model": "AC", "device_type": "climate"},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "modes": ["heat", "cool"],
            "power": False,
            "min_temperature": 20,
            "max_temperature": 22,
            "temperature_step": "1",
            "fans": "",
        },
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["errors"] == {"base": "no_setting_code"}
    receiver.receive([*panasonic.timings(panasonic.encode({"mode": "HEAT", "temperature": "21"})), -150000])
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["description_placeholders"]["number"] == "2"
    receiver.receive([*panasonic.timings(panasonic.encode({"mode": "COOL", "temperature": "21"}))[:200], -150000])
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["errors"] == {"base": "other_length"}
    receiver.receive([*panasonic.timings(panasonic.encode({"mode": "COOL", "temperature": "21"})), -150000])
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["description_placeholders"]["number"] == "3"


# Changing a recorded air conditioner's remote


async def test_change_a_recorded_air_conditioner(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """A state with a new fan speed is added; the remote is made again."""
    entry = await record_panasonic(hass, receiver, tmp_path)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "climate_menu"
    assert result["description_placeholders"]["count"] == "27"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "record_one_setting"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_INFRARED_RECEIVER_ENTITY_ID: RECEIVER, "mode": "HEAT", "temperature": "22", "fan": "veryslow"},
    )
    assert result["step_id"] == "record_setting"
    assert result["description_placeholders"]["state"] == "HEAT, 22 °C, fan VERYSLOW"
    panasonic = bundled(PANASONIC)
    state = {"mode": "HEAT", "temperature": "22", "fan": "VERYSLOW"}
    receiver.receive([*panasonic.timings(panasonic.encode(state)), -150000])
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    saved = json.loads((tmp_path / "irlingo" / "remotes" / "acme" / "AC.json").read_text())
    assert "VERYSLOW" in saved["features"]["fan"]
    assert "VERYSLOW" in entry.runtime_data.remote.features["fan"]
    # Sharing sends the capture file of the settings
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "share"})
    opened = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert "&type=climate" in opened["url"]


# Improving one of irlingo's air conditioner remotes


async def add(hass: HomeAssistant, tmp_path: Path, remote: str = PANASONIC):
    hass.config.config_dir = str(tmp_path)
    result = await start(hass, "manufacturer")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"manufacturer": remote.split("/")[0]})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_REMOTE: remote, CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}
    )
    await hass.async_block_till_done()
    return result["result"]


async def record_state(hass: HomeAssistant, receiver, entry, label: dict[str, str], timings: list[int]):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "improve_climate_menu"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "improve_settings"})
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_INFRARED_RECEIVER_ENTITY_ID: RECEIVER} | label
    )
    assert result["step_id"] == "record_setting"
    receiver.receive([*timings, -150000])
    await hass.async_block_till_done()
    return await hass.config_entries.options.async_configure(result["flow_id"], {})


async def test_another_variant_fits(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """A remote sending the states otherwise: irlingo's variant sending them
    all, in its own names, is offered, and used."""
    entry = await add(hass, tmp_path)
    assert entry.supports_options
    dke = bundled(DKE)
    for label, real in (
        (
            {"mode": "HEAT", "temperature": "22", "fan": "AUTO"},
            {"power": "ON", "mode": "HEAT", "temperature": "22", "fan": "AUTO"},
        ),
        (
            {"mode": "COOL", "temperature": "24", "fan": "SLOW"},
            {"power": "ON", "mode": "COOL", "temperature": "24", "fan": "2"},
        ),
    ):
        result = await record_state(hass, receiver, entry, label, dke.timings(dke.encode(real)))
        if result["type"] is FlowResultType.MENU:
            break
        assert result["reason"] == "improved"
        await hass.async_block_till_done()
    assert result["step_id"] == "climate_alternative"
    assert result["description_placeholders"]["alternative"] == DKE
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "use_alternative"})
    assert result["reason"] == "switched"
    await hass.async_block_till_done()
    assert entry.data[CONF_REMOTE] == DKE
    assert entry.runtime_data.remote.name == DKE


async def test_improve_an_air_conditioner(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """A state irlingo's remote sends confirmed; one with a value it lacks
    (a fan speed) added; shared as an improvement."""
    entry = await add(hass, tmp_path)
    panasonic = bundled(PANASONIC)
    result = await record_state(
        hass,
        receiver,
        entry,
        {"mode": "HEAT", "temperature": "22", "fan": "AUTO"},
        panasonic.timings(panasonic.encode({"mode": "HEAT", "temperature": "22", "fan": "AUTO"})),
    )
    assert result["reason"] == "improved"
    assert "Settings confirmed: HEAT, 22 °C, fan AUTO." in result["description_placeholders"]["summary"]
    await hass.async_block_till_done()
    # The real remote's TURBO: the fan bits of VERYFAST with another bit set
    turbo = panasonic.encode({"mode": "HEAT", "temperature": "22", "fan": "VERYFAST"})
    data = json.loads(remotes.bundled_remote_path(PANASONIC).read_text())
    data["features"]["fan"]["TURBO"] = data["features"]["fan"]["VERYFAST"]
    data["overrides"] = [
        *data.get("overrides", []),
        {"when": {"fan": "TURBO"}, "code": turbo[:150].replace("0", " ").replace("1", " ")},
    ]
    real = Remote({k: v for k, v in data.items() if k != "tests"}, "real")
    timings = real.timings(real.encode({"mode": "HEAT", "temperature": "22", "fan": "TURBO"}))
    result = await record_state(hass, receiver, entry, {"mode": "HEAT", "temperature": "22", "fan": "turbo"}, timings)
    assert result["reason"] == "improved"
    assert "Values added: fan TURBO." in result["description_placeholders"]["summary"]
    await hass.async_block_till_done()
    improved = tmp_path / "irlingo" / "remotes" / "panasonic" / "hvac_panasonic.json"
    assert "TURBO" in json.loads(improved.read_text())["features"]["fan"]
    assert "TURBO" in entry.runtime_data.remote.features["fan"]
    climate = er.async_get(hass).async_get_entity_id(CLIMATE_DOMAIN, DOMAIN, entry.entry_id)
    assert "TURBO" in hass.states.get(climate).attributes["fan_modes"]
    # Shared as an improvement
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["description_placeholders"]["count"] == "2"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "share_improvement"})
    opened = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert "title=Improved%20remote:%20panasonic%20hvac_panasonic" in opened["url"]


@pytest.mark.parametrize("name", ["fujitsu/hvac_fujitsu_awyz", "mitsubishi/hvac_mitsubishi_msy"])
def test_derive_from_a_guided_recording(name: str) -> None:
    """The plan's states, as a receiver gets them, make a remote sending what
    irlingo's sends, also for combinations not recorded."""
    remote = bundled(name)
    features = remote.features
    temps = [t for t in features["temperature"] if t.replace(".", "").isdigit()]
    modes = [m for m in settings.MODES if m in features["mode"]]
    power = "power" in features
    states = settings.plan(
        modes if power else [*modes, "OFF"] if "OFF" in features["mode"] else modes,
        temps,
        list(features.get("fan", {})),
        power,
    )
    rng = random.Random(7)
    recorded = [(s, record.received_settings(noisy(remote.timings(remote.encode(s)), rng))) for s in states]
    made = Remote(json.loads(record.derive_settings_remote(recorded, "x", remote.frequency)), "made")
    combos = [
        {"mode": m, "temperature": t, "fan": f} | ({"power": "ON"} if power else {})
        for m in modes
        for t in temps[::3]
        for f in list(features.get("fan", {"": ""}))[:3]
    ]
    for state in combos:
        state = {k: v for k, v in state.items() if k in features}
        assert record.same_code(sent_as(made, state), sent_as(remote, state)), state


def test_improve_settings_finds_the_variant() -> None:
    """improve.alternatives decodes each code in a remote's own names."""
    dke = bundled(DKE)
    recording = record.SettingsRecording("x")
    recording.put(
        {"mode": "HEAT", "temperature": "22", "fan": "AUTO"},
        sent_as(dke, {"power": "ON", "mode": "HEAT", "temperature": "22", "fan": "AUTO"}),
    )
    recording.put(
        {"mode": "COOL", "temperature": "26", "fan": "FAST"},
        sent_as(dke, {"power": "ON", "mode": "COOL", "temperature": "26", "fan": "4"}),
    )
    recording.put(
        {"mode": "OFF", "temperature": "22", "fan": "AUTO"},
        sent_as(dke, {"power": "OFF", "mode": "COOL", "temperature": "22", "fan": "AUTO"}),
    )
    found = improve.alternatives(remotes.climate_remotes(), recording)
    assert found == [DKE]
