"""Finding and recording a remote with an infrared receiver, in the config flow."""

import json
from pathlib import Path
import random

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.irlingo import config_flow
from custom_components.irlingo.const import (
    CONF_INFRARED_EMITTER_ENTITY_ID,
    CONF_INFRARED_RECEIVER_ENTITY_ID,
    CONF_REMOTE,
    DOMAIN,
)
from custom_components.irlingo.remotes import load_remote

EMITTER = "infrared.fake_emitter"
RECEIVER = "infrared.fake_receiver"


def received(remote: str, key: str, seed: int = 1) -> list[int]:
    """A key's code as a receiver reports it: durations a little off, marks
    longer, spaces shorter, and a NEC-like repeat code after it."""
    loaded = load_remote(remote)
    rng = random.Random(seed)
    timings = []
    for value in loaded.timings(loaded.encode({"key": key})):
        factor = rng.uniform(0.95, 1.05)
        timings.append(int(value * factor) + 50 if value > 0 else -max(50, int(-value * factor) - 50))
    return [*timings, -40000, 9000, -2250, 560]


async def start(hass: HomeAssistant, step: str):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.MENU
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": step})


async def press(hass: HomeAssistant, receiver, result, timings: list[int]):
    """Press a key while the flow waits for one."""
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    receiver.receive(timings)
    await hass.async_block_till_done()
    return await hass.config_entries.flow.async_configure(result["flow_id"])


async def test_without_receivers(hass: HomeAssistant, emitter) -> None:
    """Finding and recording need an infrared receiver."""
    for step in ("identify", "record"):
        result = await start(hass, step)
        assert result["type"] is FlowResultType.ABORT
        assert result["reason"] == "no_infrared_receivers"


async def test_identify(hass: HomeAssistant, emitter, receiver) -> None:
    """A key pressed finds the remotes sending it; another key narrows them
    down; the remote chosen is added like any other."""
    result = await start(hass, "identify")
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_INFRARED_RECEIVER_ENTITY_ID: RECEIVER}
    )
    result = await press(hass, receiver, result, received("sony/RM-ED011", "KEY_POWER"))
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "identify_found"
    first = int(result["description_placeholders"]["count"])
    assert first > 1  # many Sony remotes send the same power code

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "identify_press"})
    result = await press(hass, receiver, result, received("sony/RM-ED011", "KEY_VOLUMEUP", seed=2))
    assert result["step_id"] == "identify_found"
    assert int(result["description_placeholders"]["count"]) <= first

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "identify_choose"})
    assert result["type"] is FlowResultType.FORM
    selector = result["data_schema"].schema[CONF_REMOTE]
    labels = {option["value"]: option["label"] for option in selector.config["options"]}
    assert labels["sony/RM-ED011"] == "sony/RM-ED011 (KEY_POWER, KEY_VOLUMEUP)"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_REMOTE: "sony/RM-ED011"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "remote"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_REMOTE: "sony/RM-ED011", CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_REMOTE: "sony/RM-ED011", CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}


async def test_identify_no_match(hass: HomeAssistant, emitter, receiver) -> None:
    """A code no remote sends."""
    result = await start(hass, "identify")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_INFRARED_RECEIVER_ENTITY_ID: RECEIVER}
    )
    odd = [value if i % 2 == 0 else -value for i, value in enumerate([3333, 1111, 777, 2222] * 9)]
    result = await press(hass, receiver, result, odd)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_match"


async def test_no_key_pressed(hass: HomeAssistant, emitter, receiver, monkeypatch: pytest.MonkeyPatch) -> None:
    """Waiting for a key ends."""
    monkeypatch.setattr(config_flow, "RECEIVE_TIMEOUT", 0.01)
    result = await start(hass, "identify")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_INFRARED_RECEIVER_ENTITY_ID: RECEIVER}
    )
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_code"


async def test_record(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """Recording a remote key by key: it is saved with the codes it was made
    from, added, and sends what the real remote sends."""
    hass.config.config_dir = str(tmp_path)
    result = await start(hass, "record")
    assert result["type"] is FlowResultType.FORM

    form = {
        CONF_INFRARED_RECEIVER_ENTITY_ID: RECEIVER,
        "manufacturer": "Sony",
        "model": "RM-ED011",
        "device_type": "light",
    }
    result = await hass.config_entries.flow.async_configure(result["flow_id"], form)
    assert result["errors"] == {"model": "remote_exists"}  # irlingo has it

    form |= {"manufacturer": "My Brand", "model": "LED candles"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], form)
    keys = ["ON", "OFF", "TIMER"]
    for number, key in enumerate(keys):
        result = await press(hass, receiver, result, received("generic/led_candles_4", key, seed=number))
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "record_key"
        if number == 1:
            result = await hass.config_entries.flow.async_configure(result["flow_id"], {"key": "ON"})
            assert result["errors"] == {"key": "key_exists"}
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"key": key})
        assert result["type"] is FlowResultType.MENU
        assert result["step_id"] == "record_next"
        step = "record_press" if number < len(keys) - 1 else "record_finish"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": step})

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "remote"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_REMOTE: "my_brand/LED_candles", CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["description"] == "recorded"
    assert result["data"] == {CONF_REMOTE: "my_brand/LED_candles", CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}

    saved = tmp_path / "irlingo" / "remotes" / "my_brand" / "LED_candles.json"
    remote = json.loads(saved.read_text())
    assert remote["types"] == ["light"]
    assert list(remote["features"]["key"]) == keys
    captures = (tmp_path / "irlingo" / "captures" / "my_brand" / "LED_candles.jsonl").read_text().splitlines()
    assert [json.loads(line)["features"] for line in captures[1:]] == [{"key": key} for key in keys]

    await hass.async_block_till_done()
    entry_id = result["result"].entry_id
    button = er.async_get(hass).async_get_entity_id("button", DOMAIN, f"{entry_id}_key_ON")
    assert button is not None
    await hass.services.async_call("button", "press", {"entity_id": button}, blocking=True)
    sent = emitter.commands[-1].get_raw_timings()
    original = load_remote("generic/led_candles_4")
    expected = original.timings(original.encode({"key": "ON"}))
    assert len(sent) == len(expected)
    assert all(
        abs(abs(a) - abs(b)) <= 0.25 * abs(b) and (a > 0) == (b > 0) for a, b in zip(sent, expected, strict=True)
    )
