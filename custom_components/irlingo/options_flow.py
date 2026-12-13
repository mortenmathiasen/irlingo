"""Options flow: change a remote recorded in Home Assistant, or improve one of
irlingo's remotes.

A recorded remote's keys are added or recorded again with the recording steps
of the config flow, renamed or deleted, and the carrier changed. The capture
file is the source: each change rewrites it and makes the remote from it
again, as recording does.

One of irlingo's remotes is improved with keys recorded from the real remote
(improve.py): keys it lacks are added, keys it sends otherwise are corrected,
and a measured carrier replaces its own. The improved remote is kept among
the user's own, in place of irlingo's, until a release has the improvement.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
from typing import Any
from urllib.parse import quote, urlencode
import zlib

from homeassistant.components.infrared import (
    DOMAIN as INFRARED_DOMAIN,
    async_get_emitters,
    async_get_receivers,
)
from homeassistant.config_entries import ConfigEntry, ConfigFlowResult, OptionsFlow
from homeassistant.data_entry_flow import UnknownFlow
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)
import voluptuous as vol

from .const import (
    CONF_DUTY_CYCLE,
    CONF_FREQUENCY,
    CONF_INFRARED_EMITTER_ENTITY_ID,
    CONF_KEY,
    CONF_REMOTE,
    DOMAIN,
    SHARE_URL,
)
from .encoder import EncodeError, Remote
from .improve import (
    CARRIER,
    ImproveError,
    Improvement,
    alternatives,
    improve,
    improve_settings,
    improvement_header,
    matching_key,
    summary,
)
from .record import (
    DUTYCYCLE,
    FREQUENCY,
    SETTINGS,
    RecordError,
    Recording,
    SettingsRecording,
    _ir2irlingo,
    derive_remote,
    derive_settings_remote,
    is_settings,
    parse_captures,
    parse_settings,
)
from .recording import (
    CONF_FANS,
    CONF_MAX_TEMPERATURE,
    CONF_MIN_TEMPERATURE,
    CONF_MODES,
    CONF_POWER,
    CONF_TEMPERATURE_STEP,
    MAX_FREQUENCY,
    MIN_FREQUENCY,
    RecordingSteps,
    carrier_schema,
)
from .remotes import (
    bundled_remote_path,
    climate_remotes,
    delete_own_recording,
    improvement,
    own_recording,
    save_improvement,
    save_own_remote,
    undo_improvement,
)
from .settings import BASE_TEMPERATURE

CONF_CAPTURES = "captures"
CONF_CONFIRM = "confirm"
CONF_KEYS = "keys"
# Links to the sharing form carry the capture file when it fits: GitHub answers
# 414 to links of more than about 8,000 characters
MAX_URL = 8000
# seconds before the dialog goes on from opening the form on GitHub
SHARE_OPEN_DELAY = 1.0


def _quote(text: str, safe: str = "", encoding: str | None = None, errors: str | None = None) -> str:
    """Commas and colons, the most of a capture file, stay as they are."""
    return quote(text, safe=",:", encoding=encoding, errors=errors)


def _compact(captures: str) -> str:
    """The capture file without the spaces in its JSON lines."""
    lines = []
    for line in captures.strip().splitlines():
        if line.strip() and not line.startswith("#"):
            line = json.dumps(json.loads(line), separators=(",", ":"))
        lines.append(line)
    return "\n".join(lines) + "\n"


# The first line of a compressed capture file, which the GitHub Action unpacks
COMPRESSED = "# irlingo capture file, compressed (zlib, base64url): the GitHub Action unpacks it"


def compress(captures: str) -> str:
    """The capture file compressed, in lines of 76 characters that links
    carry as they are: less than half as long."""
    packed = base64.urlsafe_b64encode(zlib.compress(captures.encode("utf-8"), 9)).decode("ascii").rstrip("=")
    return "\n".join([COMPRESSED, *(packed[i : i + 76] for i in range(0, len(packed), 76))]) + "\n"


def with_types(captures: str, types: list[str]) -> str:
    """The capture file with the remote's types at the end of its first
    line, for the remote made from the shared file."""
    lines = captures.split("\n")
    if types and lines and lines[0].startswith("#") and "; types: " not in lines[0]:
        lines[0] += "; types: " + ", ".join(types)
    return "\n".join(lines)


def share_url(
    name: str, keys: list[str], captures: str, types: list[str] | None = None, title: str = "Recorded remote"
) -> tuple[str, bool]:
    """The form sharing a recorded remote, or an improvement of one of
    irlingo's, filled in, and whether the capture file went along."""
    manufacturer, model = name.split("/")
    fields = {
        "title": f"{title}: {manufacturer} {model}",
        "manufacturer": manufacturer,
        "device": model,
        "type": ", ".join(types or []),
        "buttons": "\n".join(f"{key}: " for key in keys),
    }
    url = f"{SHARE_URL}&{urlencode(fields, quote_via=_quote)}"
    # Readable when it fits, else compressed, else copied by hand
    compact = _compact(captures)
    for text in (compact, compress(compact)):
        with_captures = f"{url}&{urlencode({'captures': text}, quote_via=_quote)}"
        if len(with_captures) <= MAX_URL:
            return with_captures, True
    return url, False


CONF_NEW_NAME = "new_name"


def _load(name: str) -> tuple[Recording | SettingsRecording, dict[str, Any]]:
    """A recorded remote's captures, of keys or of an air conditioner's
    settings, and its remote file."""
    paths = own_recording(name)
    if paths is None:
        raise RecordError(f"{name} was not recorded")
    remote_file, capture_file = paths
    try:
        data = json.loads(remote_file.read_text(encoding="utf-8"))
        text = capture_file.read_text(encoding="utf-8")
        recording = parse_settings(text) if is_settings(text) else parse_captures(text)
    except (OSError, ValueError) as err:
        raise RecordError(str(err)) from err
    if not isinstance(data, dict):
        raise RecordError(f"{remote_file} is not a remote")
    return recording, data


def _load_improvable(name: str) -> tuple[dict[str, Any], Recording | SettingsRecording | None]:
    """One of irlingo's remotes with keys or an air conditioner's settings,
    and what was recorded to improve it, if any."""
    path = bundled_remote_path(name)
    if path is None:
        raise RecordError(f"irlingo has no remote {name}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        raise RecordError(str(err)) from err
    features = data.get("features") if isinstance(data, dict) else None
    if not isinstance(features, dict) or not (isinstance(features.get("key"), dict) or "mode" in features):
        raise RecordError(f"{name} has no keys")
    text = improvement(name)
    if not text:
        return data, None
    return data, parse_settings(text) if is_settings(text) else parse_captures(text)


def _settings_form(states: list[dict[str, str]]) -> dict[str, Any]:
    """The settings form as an air conditioner's recorded states fill it in."""
    modes = [s["mode"] for s in states if s.get("mode") not in (None, "OFF")]
    temps = sorted({float(s["temperature"]) for s in states if "temperature" in s})
    step = min((b - a for a, b in zip(temps, temps[1:], strict=False)), default=1.0)
    return {
        CONF_MODES: list(dict.fromkeys(m.lower() for m in modes)),
        CONF_POWER: any("power" in s for s in states),
        CONF_MIN_TEMPERATURE: temps[0] if temps else 16,
        CONF_MAX_TEMPERATURE: temps[-1] if temps else 30,
        CONF_TEMPERATURE_STEP: "0.5" if step == 0.5 else "1",
        CONF_FANS: ", ".join(dict.fromkeys(s["fan"] for s in states if "fan" in s)),
    }


def _improve_settings(data: dict[str, Any], name: str, recording: SettingsRecording) -> tuple[Improvement, list[str]]:
    """The improvement, and irlingo's other remotes sending every state as
    recorded, when this one does not."""
    result = improve_settings(data, name, recording)
    found: list[str] = []
    if result.corrected or result.unmatched:
        found = [other for other in alternatives(climate_remotes(), recording) if other != name]
    return result, found


def _to_json(data: dict[str, Any]) -> str:
    return _ir2irlingo().to_json(data) + "\n"


class IrlingoOptionsFlow(RecordingSteps, OptionsFlow):
    """Change a recorded remote."""

    def __init__(self) -> None:
        """Nothing loaded yet."""
        self._init_recording()
        self._header = ""
        self._remote: dict[str, Any] = {}
        self._measured_before: tuple[int, float] | None = None
        # keys renamed (old name: new name) and deleted, for their entities
        self._renamed: dict[str, str] = {}
        self._deleted: list[str] = []
        # improving one of irlingo's remotes: its name, its file, and the
        # carrier measured for it before (frequency, duty cycle)
        self._improving: str | None = None
        self._original: dict[str, Any] = {}
        self._improved_carrier: tuple[int, float] | None = None
        # the form on GitHub sharing the remote, filled in
        self._share_url: str | None = None
        # an air conditioner's settings as recorded before (own remote, or
        # improving one of irlingo's), and a remote of irlingo's sending
        # them all, with the improvement of the remote in use
        self._saved_settings: SettingsRecording | None = None
        self._alternative: str | None = None
        self._pending: tuple[Improvement, SettingsRecording] | None = None

    @property
    def _entry(self) -> ConfigEntry:
        return self.config_entry

    def _dutycycle(self) -> float:
        value = self._remote.get("dutycycle")
        return float(value) if isinstance(value, (int, float)) and 0 < value < 1 else DUTYCYCLE

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """What to change."""
        name = self._entry.data[CONF_REMOTE]
        if await self.hass.async_add_executor_job(own_recording, name) is None:
            return await self._async_start_improving(name)
        try:
            recording, self._remote = await self.hass.async_add_executor_job(_load, name)
        except RecordError as err:
            return self.async_abort(reason="not_recorded", description_placeholders={"error": str(err)})
        self._recording = name
        self._header = recording.header
        if isinstance(recording, SettingsRecording):
            self._saved_settings = recording
            self._frequency = recording.frequency
            self._measured_before = recording.measured
            self._usual = (recording.frequency, self._dutycycle(), 0)
            return await self.async_step_climate_menu()
        self._codes = recording.codes
        self._toggles = recording.toggles
        self._frequency = recording.frequency
        self._measured_before = recording.measured
        self._usual = (recording.frequency, self._dutycycle(), 0)
        return await self.async_step_menu()

    async def _async_start_improving(self, name: str) -> ConfigFlowResult:
        """Improve one of irlingo's remotes."""
        try:
            self._original, recorded = await self.hass.async_add_executor_job(_load_improvable, name)
        except RecordError as err:
            return self.async_abort(reason="cannot_improve", description_placeholders={"error": str(err)})
        self._improving = self._recording = name
        self._remote = self._original
        self._replace_keys = True
        self._carrier_step = 100
        if isinstance(recorded, SettingsRecording):
            self._saved_settings = recorded
        elif recorded is None and "mode" in (self._original.get("features") or {}):
            self._saved_settings = SettingsRecording(improvement_header(name, None))
        if recorded is not None:
            if isinstance(recorded, Recording):
                self._codes, self._toggles = recorded.codes, recorded.toggles
            match = CARRIER.search(recorded.header)
            if match:
                self._improved_carrier = (int(match.group(1)), int(match.group(2)) / 100)
        frequency = self._original.get("frequency")
        self._frequency = int(frequency) if isinstance(frequency, (int, float)) and frequency > 0 else FREQUENCY
        self._usual = (self._frequency, self._dutycycle(), 0)
        return await self.async_step_improve_menu()

    async def async_step_improve_menu(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Improving one of irlingo's remotes: record keys, share or undo."""
        if self._saved_settings is not None:
            return await self.async_step_improve_climate_menu()
        options = ["improve_keys", "share_improvement", "undo_improvement"] if self._codes else ["improve_keys"]
        return self.async_show_menu(
            step_id="improve_menu",
            menu_options=options,
            description_placeholders={
                "remote": self._improving or "",
                "count": str(len(self._codes)),
                "keys": ", ".join(key for key, _ in self._codes) or "-",
            },
        )

    # ------------------------------------------------- air conditioners

    def _setting_schema(self, states: list[dict[str, str]], features: dict[str, Any]) -> vol.Schema:
        """The receiver and a state to record: each setting chosen among the
        remote's values, or a new one typed."""
        schema = self._receiver_schema().extend({})
        fields: dict[Any, Any] = {}
        for name in SETTINGS:
            values = list(features.get(name, {})) or list(dict.fromkeys(s[name] for s in states if name in s))
            if not values:
                continue
            # the first state of a guided recording when the remote has it
            first = {"power": "ON", "mode": "HEAT", "temperature": f"{BASE_TEMPERATURE:g}", "fan": "AUTO"}[name]
            fields[vol.Required(name, default=first if first in values else values[0])] = SelectSelector(
                SelectSelectorConfig(options=values, mode=SelectSelectorMode.DROPDOWN, custom_value=True, sort=False)
            )
        return schema.extend(fields)

    def _chosen_state(self, user_input: dict[str, Any]) -> dict[str, str]:
        """The state chosen in the form: 22 °C typed as 22."""
        state = {name: str(user_input[name]).strip() for name in SETTINGS if name in user_input}
        if "temperature" in state:
            state["temperature"] = state["temperature"].removesuffix("°C").strip()
        return {name: value if name == "temperature" else value.upper() for name, value in state.items()}

    async def async_step_climate_menu(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The changes of an air conditioner's remote recorded here."""
        assert self._saved_settings is not None
        return self.async_show_menu(
            step_id="climate_menu",
            menu_options=["record_settings", "record_one_setting", "carrier", "share", "delete_remote"],
            description_placeholders={
                "remote": self._recording or "",
                "count": str(len(self._saved_settings.states)),
            },
        )

    async def async_step_record_settings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Record all the settings again."""
        assert self._saved_settings is not None
        if not async_get_receivers(self.hass):
            return self.async_abort(reason="no_infrared_receivers")
        errors: dict[str, str] = {}
        if user_input is not None:
            states = self._settings_plan(user_input)
            if not states:
                errors["base"] = "invalid_settings"
            else:
                self._start(user_input)
                self._settings = SettingsRecording(self._saved_settings.header, frequency=self._frequency)
                self._start_settings(states)
                return await self.async_step_record_setting()
        schema = self._receiver_schema().extend(dict(self._settings_schema().schema))
        suggested = _settings_form([state for state, _ in self._saved_settings.states])
        return self.async_show_form(
            step_id="record_settings",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or suggested),
            errors=errors,
        )

    async def async_step_record_one_setting(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Record one state again, or one with a new value, e.g. a fan speed."""
        return await self._async_one_setting("record_one_setting", user_input)

    async def async_step_improve_settings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Record a state of the real remote, as its display shows it."""
        return await self._async_one_setting("improve_settings", user_input)

    async def _async_one_setting(self, step_id: str, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        assert self._saved_settings is not None
        if not async_get_receivers(self.hass):
            return self.async_abort(reason="no_infrared_receivers")
        states = [state for state, _ in self._saved_settings.states]
        features = (self._original if self._improving else self._remote).get("features") or {}
        if user_input is not None:
            self._start(user_input)
            self._settings = SettingsRecording(
                self._saved_settings.header,
                list(self._saved_settings.states),
                self._saved_settings.frequency,
                self._saved_settings.measured,
            )
            self._start_settings([self._chosen_state(user_input)])
            return await self.async_step_record_setting()
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(self._setting_schema(states, features), {}),
            description_placeholders={"remote": self._recording or ""},
        )

    async def _async_finish_settings(self) -> ConfigFlowResult:
        """Settings recorded: keep the carrier, unless one was measured now and
        none before; improving a remote, check a carrier measured now."""
        if self._improving is not None:
            if self._measured["frequency"]:
                return await self.async_step_record_carrier()
            return await self._async_improve_settings(None)
        frequency, dutycycle = self._frequency, self._dutycycle()
        if self._measured["frequency"] and self._measured_before is None:
            frequency, dutycycle = self._carrier()
        return await self._async_save(frequency, dutycycle)

    async def _async_save_settings(self, frequency: int, dutycycle: float) -> ConfigFlowResult:
        """Make an air conditioner's remote again from its settings, save it
        and its captures, and reload it."""
        self.async_remove()
        assert self._recording is not None
        recording = self._settings or self._saved_settings
        assert recording is not None
        description = str(self._remote.get("description") or self._recording)
        try:
            text = await self.hass.async_add_executor_job(
                derive_settings_remote, recording.states, description, frequency, dutycycle
            )
        except RecordError as err:
            return self.async_abort(reason="cannot_derive", description_placeholders={"error": str(err)})
        recording.frequency = frequency
        recording.measured = self._measured_carrier(dutycycle) or self._measured_before
        await self.hass.async_add_executor_job(save_own_remote, self._recording, text, recording.text())
        self.hass.config_entries.async_schedule_reload(self._entry.entry_id)
        return self.async_create_entry(data=dict(self._entry.options))

    async def async_step_improve_climate_menu(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Improving one of irlingo's air conditioner remotes."""
        assert self._saved_settings is not None
        recorded = self._saved_settings.states
        options = ["improve_settings", "share_improvement", "undo_improvement"] if recorded else ["improve_settings"]
        return self.async_show_menu(
            step_id="improve_climate_menu",
            menu_options=options,
            description_placeholders={
                "remote": self._improving or "",
                "count": str(len(recorded)),
            },
        )

    async def _async_improve_settings(self, carrier: tuple[int, float] | None) -> ConfigFlowResult:
        """Improve one of irlingo's air conditioner remotes with the states
        recorded; offer another of irlingo's remotes sending them all."""
        self.async_remove()
        assert self._improving is not None and self._settings is not None
        name = self._improving
        if carrier is not None:
            self._improved_carrier = carrier
        recording = SettingsRecording(
            improvement_header(name, self._improved_carrier),
            self._settings.states,
            self._improved_carrier[0] if self._improved_carrier else self._frequency,
            self._measured_carrier(carrier[1]) if carrier is not None else self._settings.measured,
        )
        try:
            result, found = await self.hass.async_add_executor_job(_improve_settings, self._original, name, recording)
        except ImproveError as err:
            return self.async_abort(reason="cannot_improve", description_placeholders={"error": str(err)})
        self._pending = (result, recording)
        if found:
            self._alternative = found[0]
            return await self.async_step_climate_alternative()
        return await self.async_step_keep_improvement()

    async def async_step_climate_alternative(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Another of irlingo's remotes sends every state as recorded."""
        assert self._pending is not None
        return self.async_show_menu(
            step_id="climate_alternative",
            menu_options=["use_alternative", "keep_improvement"],
            description_placeholders={
                "remote": self._improving or "",
                "alternative": self._alternative or "",
                "count": str(len(self._pending[1].states)),
                "summary": summary(self._pending[0]),
            },
        )

    async def async_step_use_alternative(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Use the other remote for this air conditioner."""
        assert self._alternative is not None
        self.hass.config_entries.async_update_entry(
            self._entry, data={**self._entry.data, CONF_REMOTE: self._alternative}
        )
        self.hass.config_entries.async_schedule_reload(self._entry.entry_id)
        return self.async_abort(reason="switched", description_placeholders={"remote": self._alternative})

    async def async_step_keep_improvement(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Keep the improved remote in place of irlingo's."""
        assert self._pending is not None and self._improving is not None
        result, recording = self._pending
        text = _to_json(result.data) if result.changed else None
        await self.hass.async_add_executor_job(save_improvement, self._improving, text, recording.text())
        self._reload_remote()
        return self.async_abort(reason="improved", description_placeholders={"summary": summary(result)})

    async def async_step_improve_keys(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Record keys of the real remote."""
        if not async_get_receivers(self.hass):
            return self.async_abort(reason="no_infrared_receivers")
        if user_input is not None:
            self._start(user_input)
            return await self.async_step_record_press()
        return self.async_show_form(
            step_id="improve_keys",
            data_schema=self.add_suggested_values_to_schema(
                self._receiving_schema(),
                {CONF_INFRARED_EMITTER_ENTITY_ID: self._entry.data.get("infrared_emitter_entity_id")},
            ),
            description_placeholders={"remote": self._improving or ""},
        )

    def _suggest_key(self, code: list[int]) -> tuple[str | None, str]:
        """Improving a remote: the remote's key sending this code, if any."""
        if self._improving is None:
            return None, ""
        try:
            remote = Remote({k: v for k, v in self._original.items() if k != "tests"}, self._improving)
        except EncodeError:
            return None, ""
        key = matching_key(remote, code)
        if key is None:
            return None, "The remote has no key sending this code: name it, as a new key or the key it should be."
        return key, f"The remote's key {key} sends this code: keep the name to confirm it."

    async def async_step_share_improvement(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Share the improvement: as sharing a recorded remote, titled
        Improved remote."""
        if user_input is not None and self._share_url:
            return self._open_sharing_form()
        assert self._improving is not None
        text = await self.hass.async_add_executor_job(improvement, self._improving) or ""
        types = self._original.get("types")
        types = [t for t in types if isinstance(t, str)] if isinstance(types, list) else []
        url, with_captures = share_url(
            self._improving, [key for key, _ in self._codes], text, types, title="Improved remote"
        )
        return self._sharing_form("share_improvement", url, with_captures, text)

    async def async_step_share_improvement_copy(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Share an improvement whose capture file is copied by hand."""
        return await self.async_step_share_improvement(user_input)

    async def async_step_undo_improvement(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Use irlingo's remote again, without the improvement."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get(CONF_CONFIRM):
                errors[CONF_CONFIRM] = "not_confirmed"
            else:
                assert self._improving is not None
                moved = await self.hass.async_add_executor_job(undo_improvement, self._improving)
                self._reload_remote()
                return self.async_abort(
                    reason="improvement_undone", description_placeholders={"folder": str(moved) if moved else "-"}
                )
        return self.async_show_form(
            step_id="undo_improvement",
            data_schema=vol.Schema({vol.Required(CONF_CONFIRM, default=False): BooleanSelector()}),
            errors=errors,
            description_placeholders={"remote": self._improving or ""},
        )

    def _reload_remote(self) -> None:
        """Reload every remote of this name, e.g. two TVs of the same model."""
        name = self._entry.data[CONF_REMOTE]
        for entry in self.hass.config_entries.async_entries(DOMAIN):
            if entry.data.get(CONF_REMOTE) == name:
                self.hass.config_entries.async_schedule_reload(entry.entry_id)

    async def _async_improve(self, carrier: tuple[int, float] | None) -> ConfigFlowResult:
        """Improve the remote with the keys recorded, keep it in place of
        irlingo's, and reload the remotes of this name."""
        self.async_remove()
        assert self._improving is not None
        name = self._improving
        if carrier is not None:
            self._improved_carrier = carrier
        measured = self._measured_carrier(carrier[1]) if carrier is not None else None
        header = improvement_header(name, self._improved_carrier)
        frequency = self._improved_carrier[0] if self._improved_carrier else self._frequency
        recording = Recording(header, self._codes, self._toggles, frequency, measured)
        try:
            result = await self.hass.async_add_executor_job(improve, self._original, name, recording)
        except ImproveError as err:
            return self.async_abort(reason="cannot_improve", description_placeholders={"error": str(err)})
        text = _to_json(result.data) if result.changed else None
        await self.hass.async_add_executor_job(save_improvement, name, text, recording.text())
        self._reload_remote()
        return self.async_abort(reason="improved", description_placeholders={"summary": summary(result)})

    async def async_step_menu(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The changes."""
        if self._improving is not None:
            return await self.async_step_improve_menu()
        if self._saved_settings is not None:
            return await self.async_step_climate_menu()
        return self.async_show_menu(
            step_id="menu",
            menu_options=["add_keys", "rerecord_key", "rename_key", "delete_keys", "carrier", "share", "delete_remote"],
            description_placeholders={
                "remote": self._recording or "",
                "count": str(len(self._codes)),
                "keys": ", ".join(key for key, _ in self._codes),
            },
        )

    def _receiving_schema(self) -> vol.Schema:
        """The receiver, and an emitter to test the keys with."""
        return self._receiver_schema().extend(
            {
                vol.Optional(CONF_INFRARED_EMITTER_ENTITY_ID): EntitySelector(
                    EntitySelectorConfig(domain=INFRARED_DOMAIN, include_entities=async_get_emitters(self.hass))
                ),
            }
        )

    def _start(self, user_input: dict[str, Any]) -> None:
        """Record with the receiver and test emitter chosen."""
        self._receiver = user_input["infrared_receiver_entity_id"]
        self._tester = user_input.get(CONF_INFRARED_EMITTER_ENTITY_ID) or None
        self._measure_carrier()

    def _keys_selector(self, multiple: bool = False) -> SelectSelector:
        return SelectSelector(
            SelectSelectorConfig(
                options=[key for key, _ in self._codes],
                mode=SelectSelectorMode.DROPDOWN,
                multiple=multiple,
                sort=False,
            )
        )

    async def async_step_add_keys(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Record more keys."""
        if not async_get_receivers(self.hass):
            return self.async_abort(reason="no_infrared_receivers")
        if user_input is not None:
            self._start(user_input)
            return await self.async_step_record_press()
        return self.async_show_form(
            step_id="add_keys",
            data_schema=self.add_suggested_values_to_schema(
                self._receiving_schema(),
                {CONF_INFRARED_EMITTER_ENTITY_ID: self._entry.data.get("infrared_emitter_entity_id")},
            ),
        )

    async def async_step_rerecord_key(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Record a key again, e.g. one that does not work."""
        if not async_get_receivers(self.hass):
            return self.async_abort(reason="no_infrared_receivers")
        keys = [key for key, _ in self._codes]
        if user_input is not None and user_input[CONF_KEY] in keys:
            self._start(user_input)
            self._rerecording = user_input[CONF_KEY]
            return await self.async_step_record_press()
        schema = vol.Schema({vol.Required(CONF_KEY): self._keys_selector()}).extend(self._receiving_schema().schema)
        return self.async_show_form(step_id="rerecord_key", data_schema=schema)

    async def async_step_rename_key(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Rename a key; its button keeps its entity id."""
        errors: dict[str, str] = {}
        keys = [key for key, _ in self._codes]
        if user_input is not None and user_input[CONF_KEY] in keys:
            old, new = user_input[CONF_KEY], user_input[CONF_NEW_NAME].strip()
            if not new:
                errors[CONF_NEW_NAME] = "invalid_key"
            elif new != old and new in keys:
                errors[CONF_NEW_NAME] = "key_exists"
            else:
                self._codes = [(new if key == old else key, code) for key, code in self._codes]
                if old in self._toggles:
                    self._toggles[new] = self._toggles.pop(old)
                if new != old:
                    self._renamed[old] = new
                return await self._async_save(self._frequency, self._dutycycle())
        schema = vol.Schema(
            {vol.Required(CONF_KEY): self._keys_selector(), vol.Required(CONF_NEW_NAME): TextSelector()}
        )
        return self.async_show_form(
            step_id="rename_key",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
        )

    async def async_step_delete_keys(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Delete keys, and their buttons."""
        errors: dict[str, str] = {}
        if user_input is not None:
            chosen = set(user_input[CONF_KEYS])
            if len(chosen) >= len(self._codes):
                errors[CONF_KEYS] = "keep_a_key"
            elif chosen:
                self._codes = [(key, code) for key, code in self._codes if key not in chosen]
                self._toggles = {key: code for key, code in self._toggles.items() if key not in chosen}
                self._deleted = sorted(chosen)
                return await self._async_save(self._frequency, self._dutycycle())
            else:
                return await self.async_step_menu()
        schema = vol.Schema({vol.Required(CONF_KEYS, default=[]): self._keys_selector(multiple=True)})
        return self.async_show_form(step_id="delete_keys", data_schema=schema, errors=errors)

    async def async_step_carrier(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change the carrier frequency and duty cycle."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                frequency = int(float(str(user_input[CONF_FREQUENCY]).strip()))
            except ValueError:
                frequency = 0
            if not MIN_FREQUENCY <= frequency <= MAX_FREQUENCY:
                errors[CONF_FREQUENCY] = "invalid_frequency"
            else:
                return await self._async_save(frequency, float(user_input[CONF_DUTY_CYCLE]) / 100)
        frequency, dutycycle = self._frequency, self._dutycycle()
        measured = self._measured_before
        return self.async_show_form(
            step_id="carrier",
            data_schema=self.add_suggested_values_to_schema(
                carrier_schema(frequency),
                user_input or {CONF_FREQUENCY: str(frequency), CONF_DUTY_CYCLE: round(dutycycle * 100)},
            ),
            errors=errors,
            description_placeholders={
                "frequency": str(frequency),
                "duty_cycle": str(round(dutycycle * 100)),
                "measured": f"{measured[0]} Hz, {round(measured[1] * 100)} %" if measured else "-",
            },
        )

    async def async_step_share(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Share the remote: the Share button opens the form on GitHub with
        the remote's name, keys and capture file filled in; a capture file
        too long for the link is shown, to be copied into the form."""
        if user_input is not None and self._share_url:
            return self._open_sharing_form()
        assert self._recording is not None
        recording: Recording | SettingsRecording = Recording(
            self._header, self._codes, self._toggles, self._frequency, self._measured_before
        )
        if self._saved_settings is not None:
            recording = self._saved_settings
        types = self._remote.get("types")
        types = [t for t in types if isinstance(t, str)] if isinstance(types, list) else []
        text = with_types(recording.text(), types)
        url, with_captures = share_url(self._recording, [key for key, _ in self._codes], text, types)
        return self._sharing_form("share", url, with_captures, text)

    async def async_step_share_copy(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Share a remote whose capture file is copied by hand."""
        return await self.async_step_share(user_input)

    def _sharing_form(self, step_id: str, url: str, with_captures: bool, text: str) -> ConfigFlowResult:
        """The sharing dialog; its Share button opens the form on GitHub."""
        self._share_url = url
        if with_captures:
            return self.async_show_form(step_id=step_id, data_schema=vol.Schema({}))
        return self.async_show_form(
            step_id=f"{step_id}_copy",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Optional(CONF_CAPTURES): TextSelector(TextSelectorConfig(multiline=True))}),
                {CONF_CAPTURES: text},
            ),
        )

    def _open_sharing_form(self) -> ConfigFlowResult:
        """Open the form on GitHub in a new tab. The frontend shows no text on
        this step in an options dialog, so the flow goes on by itself to a
        message linking to the form, in case the browser blocked the tab."""
        self.hass.async_create_task(self._async_after_opening(), eager_start=False)
        return self.async_external_step(step_id="share_open", url=self._share_url or "")

    async def _async_after_opening(self) -> None:
        await asyncio.sleep(SHARE_OPEN_DELAY)
        with contextlib.suppress(UnknownFlow):
            await self.hass.config_entries.options.async_configure(self.flow_id, {})

    async def async_step_share_open(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The form on GitHub is open."""
        return self.async_external_step_done(next_step_id="shared")

    async def async_step_shared(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Done: the form is submitted on GitHub."""
        return self.async_abort(reason="shared", description_placeholders={"share_url": self._share_url or ""})

    async def async_step_delete_remote(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Delete the remote, its buttons and its files: they are moved to
        irlingo/deleted, to be restored by hand."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get(CONF_CONFIRM):
                errors[CONF_CONFIRM] = "not_confirmed"
            else:
                assert self._recording is not None
                moved = await self.hass.async_add_executor_job(delete_own_recording, self._recording)
                self.hass.async_create_task(self.hass.config_entries.async_remove(self._entry.entry_id))
                return self.async_abort(
                    reason="remote_deleted", description_placeholders={"folder": str(moved) if moved else "-"}
                )
        return self.async_show_form(
            step_id="delete_remote",
            data_schema=vol.Schema({vol.Required(CONF_CONFIRM, default=False): BooleanSelector()}),
            errors=errors,
            description_placeholders={"remote": self._recording or ""},
        )

    async def _async_finish_recording(self) -> ConfigFlowResult:
        """Keys added or recorded again: keep the carrier, unless one was
        measured now and none before. Improving a remote: check a carrier
        measured now, else keep the one measured before, if any."""
        if self._improving is not None:
            if self._measured["frequency"]:
                return await self.async_step_record_carrier()
            return await self._async_improve(None)
        frequency, dutycycle = self._frequency, self._dutycycle()
        if self._measured["frequency"] and self._measured_before is None:
            frequency, dutycycle = self._carrier()
        return await self._async_save(frequency, dutycycle)

    async def _async_recorded(self, dutycycle: float) -> ConfigFlowResult:
        if self._improving is not None and self._settings is not None:
            return await self._async_improve_settings((self._frequency, dutycycle))
        if self._improving is not None:
            return await self._async_improve((self._frequency, dutycycle))
        return await self._async_save(self._frequency, dutycycle)

    async def _async_save(self, frequency: int, dutycycle: float) -> ConfigFlowResult:
        """Make the remote of the keys again, save it and its captures, update
        the buttons of keys renamed or deleted, and reload the remote."""
        if self._saved_settings is not None:
            return await self._async_save_settings(frequency, dutycycle)
        self.async_remove()
        assert self._recording is not None
        description = str(self._remote.get("description") or self._recording)
        types = self._remote.get("types") or ["other"]
        try:
            text = await self.hass.async_add_executor_job(
                derive_remote, self._codes, description, types, frequency, self._toggles, dutycycle
            )
        except RecordError as err:
            return self.async_abort(reason="cannot_derive", description_placeholders={"error": str(err)})
        measured = self._measured_carrier(dutycycle) or self._measured_before
        recording = Recording(self._header, self._codes, self._toggles, frequency, measured)
        await self.hass.async_add_executor_job(save_own_remote, self._recording, text, recording.text())

        registry = er.async_get(self.hass)
        entry_id = self._entry.entry_id
        for old, new in self._renamed.items():
            entity_id = registry.async_get_entity_id("button", DOMAIN, f"{entry_id}_key_{old}")
            if entity_id is not None:
                registry.async_update_entity(entity_id, new_unique_id=f"{entry_id}_key_{new}")
        for key in self._deleted:
            entity_id = registry.async_get_entity_id("button", DOMAIN, f"{entry_id}_key_{key}")
            if entity_id is not None:
                registry.async_remove(entity_id)
        self.hass.config_entries.async_schedule_reload(entry_id)
        return self.async_create_entry(data=dict(self._entry.options))
