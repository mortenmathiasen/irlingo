"""Improving one of irlingo's remotes with keys recorded from the real remote,
and the improvement shared or undone."""

import json
from pathlib import Path
import shutil
from urllib.parse import unquote

from homeassistant.config_entries import HANDLERS, SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_receiver import EMITTER, RECEIVER, assert_sends, press_key, received

from custom_components.irlingo import improve, options_flow, remotes
from custom_components.irlingo.config_flow import IrlingoConfigFlow
from custom_components.irlingo.const import (
    CONF_INFRARED_EMITTER_ENTITY_ID,
    CONF_INFRARED_RECEIVER_ENTITY_ID,
    CONF_REMOTE,
    DOMAIN,
)
from custom_components.irlingo.encoder import Remote
from custom_components.irlingo.record import Recording, parse_captures

CALENDAR = "generic/led_calendar_candle"
CANDLES = "generic/led_candles_4"
SONY = "sony/RM-ED011"


def bundled(name: str) -> dict:
    return json.loads(remotes.bundled_remote_path(name).read_text())


def code(name: str, key: str) -> list[int]:
    data = bundled(name)
    data.pop("tests", None)
    return improve.key_code(Remote(data, name), key)


def nudged(durations: list[int]) -> list[int]:
    """As a receiver gets a code: marks longer, spaces shorter."""
    return [d + 60 if i % 2 == 0 else d - 60 for i, d in enumerate(durations)]


def flipped(durations: list[int]) -> list[int]:
    """Another code of the same shape: a few long spaces short and short long."""
    spaces = sorted({d for d in durations[3::2]})
    short, long = spaces[0], spaces[-1]
    out = list(durations)
    for i in (5, 7, 9):
        out[i] = long if out[i] == short else short
    return out


# The merge


def test_confirm_add_correct() -> None:
    """Keys it sends are confirmed, new ones added, other codes corrected,
    with the remote's symbols; the carrier changes when measured otherwise."""
    timer = flipped(code(CALENDAR, "TIMER"))
    recording = Recording(
        improve.improvement_header(CALENDAR, (36700, 0.33)),
        [("ON", nudged(code(CALENDAR, "ON"))), ("CANDLES", code(CANDLES, "ON")), ("TIMER", timer)],
    )
    result = improve.improve(bundled(CALENDAR), CALENDAR, recording)
    assert (result.confirmed, result.added, result.corrected) == (["ON"], ["CANDLES"], ["TIMER"])
    assert result.carrier == (36700, 0.33)
    data = result.data
    assert (data["frequency"], data["dutycycle"]) == (36700, 0.33)
    assert set(data["symboldefinitions"]) == set(bundled(CALENDAR)["symboldefinitions"])  # its own symbols
    assert {"when": {"key": "TIMER"}, "template": data["variants"][0]["template"]} in data["variants"]
    assert list(data["features"]["key"])[-1] == "CANDLES"  # nothing removed, the new key last
    assert set(bundled(CALENDAR)["features"]["key"]) <= set(data["features"]["key"])
    remote = Remote({k: v for k, v in data.items() if k != "tests"}, CALENDAR)
    assert improve.sends(remote, "TIMER", timer)
    assert improve.sends(remote, "CANDLES", code(CANDLES, "ON"))
    assert improve.sends(remote, "ON", code(CALENDAR, "ON"))
    assert "Keys added: CANDLES." in improve.summary(result)


def test_nothing_changes() -> None:
    """Keys it sends, and a key named otherwise than the remote's, change nothing."""
    recording = Recording(
        improve.improvement_header(CALENDAR, None), [("ON", code(CALENDAR, "ON")), ("UP", code(CALENDAR, "PLUS"))]
    )
    result = improve.improve(bundled(CALENDAR), CALENDAR, recording)
    assert not result.changed
    assert result.same_as == {"UP": "PLUS"}
    assert result.data == bundled(CALENDAR)


def test_a_remote_whose_keys_are_whole_codes() -> None:
    """A converted LIRC remote, its template only separators, gets the new
    key's code as the key's value, with new symbols where its own do not fit."""
    data = bundled(SONY)
    assert set(data["template"]) <= {"-"}
    new = code(SONY, "KEY_POWER")
    for start in range(0, len(new), 26):  # the header of each of its three frames
        new[start : start + 2] = [3000, 900]
    result = improve.improve(data, SONY, Recording(improve.improvement_header(SONY, None), [("KEY_NEW", new)]))
    assert result.added == ["KEY_NEW"]
    assert result.data["features"]["key"]["KEY_NEW"].startswith(
        tuple(set(result.data["symboldefinitions"]) - set(data["symboldefinitions"]))
    )
    assert "variants" not in result.data or all(v["when"] != {"key": "KEY_NEW"} for v in result.data["variants"])


def test_no_keys() -> None:
    with pytest.raises(improve.ImproveError):
        improve.improve(
            bundled("panasonic/hvac_panasonic"), "panasonic/hvac_panasonic", Recording("x", [("ON", [1] * 20)])
        )


# In Home Assistant


async def add(hass: HomeAssistant, tmp_path: Path, remote: str = CALENDAR):
    """Add one of irlingo's remotes; its config entry."""
    hass.config.config_dir = str(tmp_path)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "add_remote"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "manufacturer"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"manufacturer": remote.split("/")[0]})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_REMOTE: remote, CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER}
    )
    await hass.async_block_till_done()
    return result["result"]


async def improve_menu(hass: HomeAssistant, entry):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "improve_menu"
    return result


async def record(hass: HomeAssistant, receiver, entry, *keys: tuple[str, list[int], list[int]]):
    """Improve the remote with these keys: name and the codes of two presses."""
    result = await improve_menu(hass, entry)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "improve_keys"})
    assert result["step_id"] == "improve_keys"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_INFRARED_RECEIVER_ENTITY_ID: RECEIVER}
    )
    notes = []
    for number, (key, first, second) in enumerate(keys):
        result = await press_key(hass, receiver, result, first, second, options=True)
        assert result["step_id"] == "record_key"
        notes.append((result["data_schema"].schema, result["description_placeholders"]["note"]))
        result = await hass.config_entries.options.async_configure(result["flow_id"], {"key": key})
        step = "record_press" if number < len(keys) - 1 else "record_finish"
        result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": step})
    await hass.async_block_till_done()
    return result, notes


def button(hass: HomeAssistant, entry, key: str) -> str | None:
    return er.async_get(hass).async_get_entity_id("button", DOMAIN, f"{entry.entry_id}_key_{key}")


async def test_improve_share_and_undo(hass: HomeAssistant, emitter, receiver, tmp_path: Path) -> None:
    """Keys recorded improve irlingo's remote: a new key gets a button that
    sends its code; the improvement can be shared and undone."""
    entry = await add(hass, tmp_path)
    assert button(hass, entry, "CANDLES") is None
    result, notes = await record(
        hass,
        receiver,
        entry,
        ("ON", received(CALENDAR, "ON", 1), received(CALENDAR, "ON", 2)),
        ("CANDLES", received(CANDLES, "ON", 1), received(CANDLES, "ON", 2)),
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "improved"
    assert "Keys added: CANDLES." in result["description_placeholders"]["summary"]
    assert "Keys confirmed: ON." in result["description_placeholders"]["summary"]
    # The remote's key sending a code is suggested
    assert "ON sends this code" in notes[0][1]
    assert [(k.description or {}).get("suggested_value") for k in notes[0][0]] == ["ON"]
    assert "no key sending this code" in notes[1][1]

    improved = tmp_path / "irlingo" / "remotes" / "generic" / "led_calendar_candle.json"
    recorded = tmp_path / "irlingo" / "improvements" / "generic" / "led_calendar_candle.jsonl"
    assert "CANDLES" in json.loads(improved.read_text())["features"]["key"]
    assert recorded.read_text().startswith("# improves generic/led_calendar_candle, recorded in Home Assistant")
    candles = button(hass, entry, "CANDLES")
    assert candles is not None
    await hass.services.async_call("button", "press", {"entity_id": candles}, blocking=True)
    assert_sends(emitter.commands[-1].get_raw_timings(), CANDLES, "ON")

    # Recorded again with the improvement kept: the keys add up
    result = await improve_menu(hass, entry)
    assert result["description_placeholders"]["keys"] == "ON, CANDLES"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "share_improvement"})
    assert result["step_id"] == "share_improvement"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.EXTERNAL_STEP
    url = result["url"]
    assert "title=Improved%20remote:%20generic%20led_calendar_candle" in url
    carried = unquote(url.split("&captures=")[1])
    assert carried.startswith("# improves generic/led_calendar_candle")
    assert [k for k, _ in parse_captures(carried).codes] == ["ON", "CANDLES"]
    await hass.async_block_till_done()
    done = await hass.config_entries.options.async_configure(result["flow_id"])  # as the frontend does
    assert done["reason"] == "shared"
    result = await improve_menu(hass, entry)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "undo_improvement"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"confirm": False})
    assert result["errors"] == {"confirm": "not_confirmed"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"confirm": True})
    assert result["reason"] == "improvement_undone"
    await hass.async_block_till_done()
    assert not improved.exists()
    assert not recorded.exists()
    assert len(list((tmp_path / "irlingo" / "deleted" / "generic").iterdir())) == 2
    assert "CANDLES" not in entry.runtime_data.remote.features["key"]


async def test_measured_carrier(hass: HomeAssistant, emitter, receiver, tmp_path: Path, monkeypatch) -> None:
    """A carrier measured while recording is checked, to 100 Hz, and kept."""
    entry = await add(hass, tmp_path)
    flow_class = options_flow.IrlingoOptionsFlow

    def measure(self) -> None:
        self._measured = {"frequency": [36710.0, 36690.0], "duty": [33.0, 33.0]}

    monkeypatch.setattr(flow_class, "_measure_carrier", measure)
    result, _ = await record(hass, receiver, entry, ("ON", received(CALENDAR, "ON", 1), received(CALENDAR, "ON", 2)))
    assert result["step_id"] == "record_carrier_measured"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"frequency": "36700", "duty_cycle": 33}
    )
    assert result["reason"] == "improved"
    await hass.async_block_till_done()
    improved = json.loads((tmp_path / "irlingo" / "remotes" / "generic" / "led_calendar_candle.json").read_text())
    assert (improved["frequency"], improved["dutycycle"]) == (36700, 0.33)
    assert entry.runtime_data.remote.frequency == 36700


async def test_released_improvement(hass: HomeAssistant, emitter, receiver, tmp_path: Path, monkeypatch) -> None:
    """Once irlingo's remote has the improvement, e.g. after a release, the
    improved copy goes and irlingo's is used again."""
    entry = await add(hass, tmp_path)
    await record(hass, receiver, entry, ("CANDLES", received(CANDLES, "ON", 1), received(CANDLES, "ON", 2)))
    improved = tmp_path / "irlingo" / "remotes" / "generic" / "led_calendar_candle.json"
    assert improved.exists()
    # The release: irlingo's remotes have the improved one
    release = tmp_path / "release"
    shutil.copytree(remotes.remotes_dir(), release, ignore=shutil.ignore_patterns("*.json"), dirs_exist_ok=True)
    (release / "generic").mkdir(exist_ok=True)
    shutil.copy(improved, release / "generic" / "led_calendar_candle.json")
    monkeypatch.setattr(remotes, "remotes_dir", lambda: release)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    await hass.async_block_till_done()
    assert not improved.exists()
    assert "CANDLES" in entry.runtime_data.remote.features["key"]


async def test_options_before_setup(hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Home Assistant asks whether an entry has options once, maybe before it
    is set up, and keeps the answer."""
    hass.config.config_dir = str(tmp_path)
    # Registered when its module is first imported, which may have been in
    # another test: Home Assistant's registry of flows is restored after each
    monkeypatch.setitem(HANDLERS, DOMAIN, IrlingoConfigFlow)
    for remote, options in ((SONY, True), ("panasonic/hvac_panasonic", True)):
        entry = MockConfigEntry(domain=DOMAIN, data={CONF_REMOTE: remote})
        entry.add_to_hass(hass)
        assert entry.supports_options is options, remote


def test_menu_titles_without_placeholders() -> None:
    """The frontend fills in no placeholders in a menu's title."""
    strings = json.loads((Path(remotes.__file__).parent / "strings.json").read_text())
    for section in ("config", "options"):
        for step, texts in strings[section]["step"].items():
            if "menu_options" in texts:
                assert "{" not in texts.get("title", ""), step
