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


def received(remote: str, key: str, seed: int = 1, toggled: bool = False) -> list[int]:
    """A key's code as a receiver reports it: durations a little off, marks
    longer, spaces shorter, and a NEC-like repeat code after it."""
    loaded = load_remote(remote)
    rng = random.Random(seed)
    timings = []
    for value in loaded.timings(loaded.encode({"key": key}, toggled)):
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


async def press_key(hass: HomeAssistant, receiver, result, *codes: list[int]):
    """Press a key as often as the flow asks, sending these codes in turn."""
    for code in codes:
        result = await press(hass, receiver, result, code)
    return result


async def start_recording(hass: HomeAssistant, tmp_path: Path, manufacturer: str = "My Brand", **carrier):
    """Start recording <manufacturer>/LED_candles; carrier has the frequency
    and the emitter to test with, if not the defaults."""
    hass.config.config_dir = str(tmp_path)
    result = await start(hass, "record")
    form = {
        CONF_INFRARED_RECEIVER_ENTITY_ID: RECEIVER,
        "manufacturer": manufacturer,
        "model": "LED candles",
        "device_type": "light",
    }
    result = await hass.config_entries.flow.async_configure(result["flow_id"], form)
    assert result["step_id"] == "record_carrier"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"frequency": "38000"} | carrier)
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    assert result["progress_action"] == "press_key"
    return result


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
    assert result["step_id"] == "record_carrier"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"frequency": "38000", CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}
    )
    keys = ["ON", "OFF", "TIMER"]
    for number, key in enumerate(keys):
        result = await press(hass, receiver, result, received("generic/led_candles_4", key, seed=number))
        assert result["type"] is FlowResultType.SHOW_PROGRESS
        assert result["progress_action"] == "press_again"
        result = await press(hass, receiver, result, received("generic/led_candles_4", key, seed=number + 10))
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "record_key"
        if number == 1:
            result = await hass.config_entries.flow.async_configure(result["flow_id"], {"key": "ON"})
            assert result["errors"] == {"key": "key_exists"}
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"key": key})
        assert result["type"] is FlowResultType.MENU
        assert result["step_id"] == "record_next"
        assert result["menu_options"] == ["record_press", "record_test", "record_finish"]
        step = "record_press" if number < len(keys) - 1 else "record_finish"
        if step == "record_finish":
            # The keys sent to the device before the remote is saved
            result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "record_test"})
            assert result["step_id"] == "record_test"
            result = await hass.config_entries.flow.async_configure(result["flow_id"], {"key": "OFF"})
            assert result["type"] is FlowResultType.MENU
            assert result["step_id"] == "record_tested"
            assert_sends(emitter.commands[-1].get_raw_timings(), "generic/led_candles_4", "OFF")
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": step})

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "remote"
    suggested = {str(key): (key.description or {}).get("suggested_value") for key in result["data_schema"].schema}
    assert suggested[CONF_REMOTE] == "my_brand/LED_candles"
    assert suggested[CONF_INFRARED_EMITTER_ENTITY_ID] == EMITTER  # the one the keys were tested with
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
    assert_sends(emitter.commands[-1].get_raw_timings(), "generic/led_candles_4", "ON")


def assert_sends(sent: list[int], remote: str, key: str, toggled: bool = False) -> None:
    """The timings sent are those of the key of an irlingo remote."""
    original = load_remote(remote)
    expected = original.timings(original.encode({"key": key}, toggled))
    assert len(sent) == len(expected)
    assert all(
        abs(abs(a) - abs(b)) <= 0.25 * abs(b) and (a > 0) == (b > 0) for a, b in zip(sent, expected, strict=True)
    )


async def test_record_carrier_of_the_manufacturer(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """The frequency suggested is the one most of irlingo's remotes of the
    manufacturer use, 38 kHz for one it has none of; any other can be typed."""
    hass.config.config_dir = str(tmp_path)
    usual = {"Philips": "36000", "Sony": "40000", "Samsung": "38000", "My Brand": "38000"}
    for manufacturer, expected in usual.items():
        result = await start(hass, "record")
        form = {
            CONF_INFRARED_RECEIVER_ENTITY_ID: RECEIVER,
            "manufacturer": manufacturer,
            "model": "Recorded",
            "device_type": "tv",
        }
        result = await hass.config_entries.flow.async_configure(result["flow_id"], form)
        assert result["step_id"] == "record_carrier"
        suggested = {str(key): (key.description or {}).get("suggested_value") for key in result["data_schema"].schema}
        assert suggested["frequency"] == expected, manufacturer
        assert result["description_placeholders"]["frequency"] == expected
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"frequency": "fast"})
    assert result["errors"] == {"frequency": "invalid_frequency"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"frequency": "37000"})
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    result = await press_key(hass, receiver, result, *[received("generic/led_candles_4", "ON", i) for i in (1, 2)])
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"key": "ON"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "record_finish"})
    saved = json.loads((tmp_path / "irlingo" / "remotes" / "my_brand" / "Recorded.json").read_text())
    assert saved["frequency"] == 37000


async def test_record_a_key_received_in_part(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """Two presses that differ need a third: the same as the second means
    the first was received in part."""
    result = await start_recording(hass, tmp_path)
    whole = received("generic/led_candles_4", "ON")
    result = await press_key(hass, receiver, result, whole[:30], whole, received("generic/led_candles_4", "ON", 2))
    assert result["step_id"] == "record_key"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"key": "ON"})
    assert result["menu_options"] == ["record_press", "record_finish"]  # no emitter to test with
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "record_finish"})
    assert result["step_id"] == "remote"
    saved = json.loads((tmp_path / "irlingo" / "remotes" / "my_brand" / "LED_candles.json").read_text())
    assert "toggle" not in saved


async def test_record_a_remote_with_a_toggle_bit(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """An RC5 remote sends two codes in turn: both are kept, and sent in turn
    when the keys are tested and by the remote added."""
    rc5 = "philips/28PT7207_Philips_28PT7207"
    keys = list(load_remote(rc5).features["key"])[:3]
    result = await start_recording(hass, tmp_path, frequency="36000", **{CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER})
    for number, key in enumerate(keys):
        codes = [received(rc5, key, number * 3 + i, toggled=i == 1) for i in range(3)]
        result = await press_key(hass, receiver, result, *codes)
        assert result["step_id"] == "record_key"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"key": key})
        step = "record_press" if number < len(keys) - 1 else "record_test"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": step})
    for toggled in (False, True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"key": keys[0]})
        assert result["step_id"] == "record_tested"
        command = emitter.commands[-1]
        assert command.modulation == 36000
        assert_sends(command.get_raw_timings(), rc5, keys[0], toggled)
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "record_test"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"key": keys[1]})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "record_finish"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_REMOTE: "my_brand/LED_candles", CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    saved = json.loads((tmp_path / "irlingo" / "remotes" / "my_brand" / "LED_candles.json").read_text())
    assert saved["frequency"] == 36000
    assert list(saved["toggle"]["key"]) == keys
    captures = (tmp_path / "irlingo" / "captures" / "my_brand" / "LED_candles.jsonl").read_text().splitlines()
    assert [json.loads(line).get("toggled", False) for line in captures[1:]] == [False, True] * len(keys)

    await hass.async_block_till_done()
    entry_id = result["result"].entry_id
    button = er.async_get(hass).async_get_entity_id("button", DOMAIN, f"{entry_id}_key_{keys[2]}")
    for toggled in (False, True):
        await hass.services.async_call("button", "press", {"entity_id": button}, blocking=True)
        assert_sends(emitter.commands[-1].get_raw_timings(), rc5, keys[2], toggled)


async def test_record_three_different_codes(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """Three presses sending different codes: the key is recorded again."""
    result = await start_recording(hass, tmp_path)
    codes = [received("generic/led_candles_4", key) for key in ("ON", "OFF", "TIMER")]
    result = await press_key(hass, receiver, result, *codes)
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "record_unclear"
    assert result["menu_options"] == ["record_press"]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "record_press"})
    result = await press_key(hass, receiver, result, codes[0], codes[0])
    assert result["step_id"] == "record_key"
