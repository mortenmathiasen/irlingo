"""Changing a recorded remote in its options flow."""

import base64
import json
from pathlib import Path
from urllib.parse import unquote
import zlib

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er, issue_registry as ir
import pytest
from test_receiver import (
    EMITTER,
    RECEIVER,
    assert_sends,
    finish,
    press_key,
    received,
    start_recording,
    suggested_values,
)

from custom_components.irlingo import repairs, share as share_module
from custom_components.irlingo.const import CONF_INFRARED_EMITTER_ENTITY_ID, CONF_REMOTE, DOMAIN

CANDLES = "generic/led_candles_4"


async def record_candles(hass: HomeAssistant, receiver, tmp_path: Path, keys=("ON", "OFF")):
    """Record LED candles with these keys, and add them; the config entry."""
    result = await start_recording(hass, tmp_path)
    for number, key in enumerate(keys):
        result = await press_key(hass, receiver, result, received(CANDLES, key, 1), received(CANDLES, key, 2))
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"key": key})
        if number < len(keys) - 1:
            result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "record_press"})
    result = await finish(hass, result)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_REMOTE: "my_brand/LED_candles", CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    return result["result"]


def button(hass: HomeAssistant, entry, key: str) -> str | None:
    return er.async_get(hass).async_get_entity_id("button", DOMAIN, f"{entry.entry_id}_key_{key}")


async def push(hass: HomeAssistant, entity_id: str) -> None:
    await hass.services.async_call("button", "press", {"entity_id": entity_id}, blocking=True)


async def change(hass: HomeAssistant, entry, step: str):
    """Open the options flow and choose a change."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "menu"
    return await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": step})


async def saved(hass: HomeAssistant, result) -> None:
    """The change is saved and the remote reloaded."""
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()


def remote_file(tmp_path: Path) -> dict:
    return json.loads((tmp_path / "irlingo" / "remotes" / "my_brand" / "LED_candles.json").read_text())


def capture_lines(tmp_path: Path) -> list[dict]:
    text = (tmp_path / "irlingo" / "captures" / "my_brand" / "LED_candles.jsonl").read_text()
    return [json.loads(line) for line in text.splitlines() if not line.startswith("#")]


async def test_which_remotes_have_options(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """A recorded remote has options, and irlingo's remotes with keys, to
    improve them, air conditioners too."""
    entry = await record_candles(hass, receiver, tmp_path)
    assert entry.supports_options
    for remote, options in (("sony/RM-ED011", True), ("panasonic/hvac_panasonic", True)):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "add_remote"})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "manufacturer"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"manufacturer": remote.split("/")[0]}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_REMOTE: remote, CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}
        )
        await hass.async_block_till_done()
        assert result["result"].supports_options is options, remote


async def test_add_keys(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """Keys recorded later get buttons; the others stay."""
    entry = await record_candles(hass, receiver, tmp_path)
    on = button(hass, entry, "ON")
    result = await change(hass, entry, "add_keys")
    assert result["step_id"] == "add_keys"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"infrared_receiver_entity_id": RECEIVER, CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}
    )
    timer = (received(CANDLES, "TIMER", 1), received(CANDLES, "TIMER", 2))
    result = await press_key(hass, receiver, result, *timer, options=True)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"key": "OFF"})
    assert result["errors"] == {"key": "key_exists"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"key": "TIMER"})
    assert result["menu_options"] == ["record_press", "record_test", "record_finish"]
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "record_test"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"key": "TIMER"})
    assert_sends(emitter.commands[-1].get_raw_timings(), CANDLES, "TIMER")
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "record_finish"})
    await saved(hass, result)

    assert list(remote_file(tmp_path)["features"]["key"]) == ["ON", "OFF", "TIMER"]
    assert [line["features"]["key"] for line in capture_lines(tmp_path)] == ["ON", "OFF", "TIMER"]
    assert button(hass, entry, "ON") == on
    await push(hass, button(hass, entry, "TIMER"))
    assert_sends(emitter.commands[-1].get_raw_timings(), CANDLES, "TIMER")


async def test_record_a_key_again(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """A key recorded again keeps its name and button, and sends its new code."""
    entry = await record_candles(hass, receiver, tmp_path)
    result = await change(hass, entry, "rerecord_key")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"key": "ON", "infrared_receiver_entity_id": RECEIVER}
    )
    timer = (received(CANDLES, "TIMER", 1), received(CANDLES, "TIMER", 2))
    result = await press_key(hass, receiver, result, *timer, options=True)
    await saved(hass, result)
    await push(hass, button(hass, entry, "ON"))
    assert_sends(emitter.commands[-1].get_raw_timings(), CANDLES, "TIMER")


async def test_rename_a_key(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """A key renamed keeps its button's entity id."""
    entry = await record_candles(hass, receiver, tmp_path)
    on = button(hass, entry, "ON")
    result = await change(hass, entry, "rename_key")
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"key": "ON", "new_name": "OFF"})
    assert result["errors"] == {"new_name": "key_exists"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"key": "ON", "new_name": "POWER"})
    await saved(hass, result)
    assert list(remote_file(tmp_path)["features"]["key"]) == ["POWER", "OFF"]
    assert button(hass, entry, "POWER") == on
    assert button(hass, entry, "ON") is None
    await push(hass, on)
    assert_sends(emitter.commands[-1].get_raw_timings(), CANDLES, "ON")


async def test_delete_keys(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """Keys deleted lose their buttons; one key is kept."""
    entry = await record_candles(hass, receiver, tmp_path, ("ON", "OFF", "TIMER"))
    result = await change(hass, entry, "delete_keys")
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"keys": ["ON", "OFF", "TIMER"]})
    assert result["errors"] == {"keys": "keep_a_key"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"keys": ["OFF", "TIMER"]})
    await saved(hass, result)
    assert list(remote_file(tmp_path)["features"]["key"]) == ["ON"]
    assert button(hass, entry, "OFF") is None
    assert button(hass, entry, "TIMER") is None
    assert button(hass, entry, "ON") is not None


async def test_change_the_carrier(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """The carrier form shows the remote's; the buttons send the new one."""
    entry = await record_candles(hass, receiver, tmp_path)
    result = await change(hass, entry, "carrier")
    assert result["step_id"] == "carrier"
    assert result["description_placeholders"]["frequency"] == "38000"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"frequency": "1", "duty_cycle": 50})
    assert result["errors"] == {"frequency": "invalid_frequency"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"frequency": "36000", "duty_cycle": 33}
    )
    await saved(hass, result)
    data = remote_file(tmp_path)
    assert (data["frequency"], data["dutycycle"]) == (36000, 0.33)
    assert {line["frequency"] for line in capture_lines(tmp_path)} == {36000}
    await push(hass, button(hass, entry, "OFF"))
    assert emitter.commands[-1].modulation == 36000


async def share(hass: HomeAssistant, entry, step: str = "share"):
    """Open the sharing dialog and press Share: the dialog, and the step
    opening the form on GitHub."""
    form = await change(hass, entry, step)
    assert form["type"] is FlowResultType.FORM
    assert form["step_id"].startswith(step)
    opened = await hass.config_entries.options.async_configure(form["flow_id"], {})
    assert opened["type"] is FlowResultType.EXTERNAL_STEP
    assert opened["step_id"] == "share_open"
    # the dialog goes on by itself, to a message linking to the form
    await hass.async_block_till_done()
    assert [flow["step_id"] for flow in hass.config_entries.options.async_progress()] == ["shared"]
    done = await hass.config_entries.options.async_configure(form["flow_id"])  # as the frontend does
    assert done["type"] is FlowResultType.ABORT
    assert done["reason"] == "shared"
    assert done["description_placeholders"] == {"share_url": opened["url"]}
    return form, opened


async def test_share(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """Share opens the sharing form on GitHub, filled in."""
    entry = await record_candles(hass, receiver, tmp_path)
    form, opened = await share(hass, entry)
    assert form["step_id"] == "share"
    assert form["data_schema"].schema == {}  # nothing to copy
    saved = (tmp_path / "irlingo" / "captures" / "my_brand" / "LED_candles.jsonl").read_text()
    # the remote's types go along at the end of the first line
    first, rest = saved.split("\n", 1)
    captures = f"{first}; types: light\n{rest}"
    url = opened["url"]
    assert url.startswith("https://github.com/mortenmathiasen/irlingo/issues/new?template=recorded_remote.yml&")
    assert "title=Recorded%20remote:%20my_brand%20LED_candles" in url
    assert "&manufacturer=my_brand&device=LED_candles&type=light&buttons=ON:%20%0AOFF:%20&captures=" in url
    # the capture file goes along, without spaces, its commas and colons as they are
    carried = unquote(url.split("&captures=")[1])
    assert carried.splitlines()[0] == first + "; types: light"
    assert [json.loads(line) for line in carried.splitlines()[1:]] == [
        json.loads(line) for line in captures.splitlines()[1:]
    ]
    assert '"durations":[' in carried
    assert ",%22durations%22:[" not in url and "%2C" not in url
    # The dialog's button is Share
    strings = json.loads((Path(__file__).parents[2] / "custom_components/irlingo/strings.json").read_text())
    for step in ("share", "share_copy", "share_improvement", "share_improvement_copy"):
        assert strings["options"]["step"][step]["submit"] == "Share"
    assert "({share_url})" in strings["options"]["abort"]["shared"]


def shared_captures(tmp_path: Path) -> str:
    first, rest = (tmp_path / "irlingo" / "captures" / "my_brand" / "LED_candles.jsonl").read_text().split("\n", 1)
    return f"{first}; types: light\n{rest}"


async def test_share_compressed(
    hass: HomeAssistant, emitter, receiver, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A capture file too long for the link as it is goes along compressed."""
    entry = await record_candles(hass, receiver, tmp_path)
    captures = shared_captures(tmp_path)
    plain, _ = share_module.share_url("my_brand/LED_candles", ["ON", "OFF"], captures, ["light"])
    monkeypatch.setattr(share_module, "MAX_URL", len(plain) - 1)
    form, opened = await share(hass, entry)
    assert form["step_id"] == "share"
    url = opened["url"]
    assert len(url) < len(plain)
    carried = unquote(url.split("&captures=")[1]).splitlines()
    assert carried[0] == share_module.COMPRESSED
    packed = "".join(carried[1:])
    unpacked = zlib.decompress(base64.urlsafe_b64decode(packed + "=" * (-len(packed) % 4))).decode()
    assert unpacked == share_module._compact(captures)


async def test_share_a_long_capture_file(
    hass: HomeAssistant, emitter, receiver, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A capture file too long for the link is shown, to copy into the form."""
    entry = await record_candles(hass, receiver, tmp_path)
    monkeypatch.setattr(share_module, "MAX_URL", 500)
    form, opened = await share(hass, entry)
    assert form["step_id"] == "share_copy"
    assert suggested_values(form) == {"captures": shared_captures(tmp_path)}
    assert opened["url"].endswith("&manufacturer=my_brand&device=LED_candles&type=light&buttons=ON:%20%0AOFF:%20")


async def test_delete_the_remote(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """Deleting asks first, removes the entry and moves the files away."""
    entry = await record_candles(hass, receiver, tmp_path)
    result = await change(hass, entry, "delete_remote")
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"confirm": False})
    assert result["errors"] == {"confirm": "not_confirmed"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"confirm": True})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "remote_deleted"
    await hass.async_block_till_done()
    assert hass.config_entries.async_get_entry(entry.entry_id) is None
    assert not (tmp_path / "irlingo" / "remotes" / "my_brand" / "LED_candles.json").exists()
    moved = sorted(p.suffix for p in (tmp_path / "irlingo" / "deleted" / "my_brand").iterdir())
    assert moved == [".json", ".jsonl"]


async def test_released_remote(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """A recorded remote irlingo has itself raises a repair; fixing it
    switches to irlingo's, keeping the buttons' entity ids."""
    entry = await record_candles(hass, receiver, tmp_path)
    await hass.async_block_till_done(wait_background_tasks=True)
    issue = ir.async_get(hass).async_get_issue(DOMAIN, f"released_{entry.entry_id}")
    assert issue is not None
    assert issue.data["remote"] == "generic/led_candles_4"
    assert issue.data["keys"] == {"ON": "ON", "OFF": "OFF"}
    on = button(hass, entry, "ON")

    flow = await repairs.async_create_fix_flow(hass, issue.issue_id, issue.data)
    flow.hass, flow.handler, flow.flow_id = hass, DOMAIN, "fix"
    result = await flow.async_step_init()
    assert result["step_id"] == "confirm"
    result = await flow.async_step_confirm({})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.data[CONF_REMOTE] == "generic/led_candles_4"
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"released_{entry.entry_id}") is None
    assert not (tmp_path / "irlingo" / "remotes" / "my_brand" / "LED_candles.json").exists()
    assert button(hass, entry, "ON") == on
    await push(hass, on)
    assert_sends(emitter.commands[-1].get_raw_timings(), CANDLES, "ON")
    # irlingo's remote now: it can be improved, no longer changed
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "improve_menu"
