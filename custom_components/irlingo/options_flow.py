"""Options flow: change a remote recorded in Home Assistant. Keys are added or
recorded again with the recording steps of the config flow, renamed or
deleted, and the carrier changed. The capture file is the source: each change
rewrites it and makes the remote from it again, as recording does."""

from __future__ import annotations

import base64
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
from .record import DUTYCYCLE, RecordError, Recording, derive_remote, parse_captures
from .recording import MAX_FREQUENCY, MIN_FREQUENCY, RecordingSteps, carrier_schema
from .remotes import delete_own_recording, own_recording, save_own_remote

CONF_CAPTURES = "captures"
CONF_CONFIRM = "confirm"
CONF_KEYS = "keys"
# Links to the sharing form carry the capture file when it fits: GitHub answers
# 414 to links of more than about 8,000 characters
MAX_URL = 8000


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


def share_url(name: str, keys: list[str], captures: str, types: list[str] | None = None) -> tuple[str, bool]:
    """The form sharing a recorded remote, filled in, and whether the capture
    file went along."""
    manufacturer, model = name.split("/")
    fields = {
        "title": f"Recorded remote: {manufacturer} {model}",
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


def _load(name: str) -> tuple[Recording, dict[str, Any]]:
    """A recorded remote's captures and remote file."""
    paths = own_recording(name)
    if paths is None:
        raise RecordError(f"{name} was not recorded")
    remote_file, capture_file = paths
    try:
        data = json.loads(remote_file.read_text(encoding="utf-8"))
        recording = parse_captures(capture_file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        raise RecordError(str(err)) from err
    if not isinstance(data, dict):
        raise RecordError(f"{remote_file} is not a remote")
    return recording, data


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

    @property
    def _entry(self) -> ConfigEntry:
        return self.config_entry

    def _dutycycle(self) -> float:
        value = self._remote.get("dutycycle")
        return float(value) if isinstance(value, (int, float)) and 0 < value < 1 else DUTYCYCLE

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """What to change."""
        name = self._entry.data[CONF_REMOTE]
        try:
            recording, self._remote = await self.hass.async_add_executor_job(_load, name)
        except RecordError as err:
            return self.async_abort(reason="not_recorded", description_placeholders={"error": str(err)})
        self._recording = name
        self._header = recording.header
        self._codes = recording.codes
        self._toggles = recording.toggles
        self._frequency = recording.frequency
        self._measured_before = recording.measured
        self._usual = (recording.frequency, self._dutycycle(), 0)
        return await self.async_step_menu()

    async def async_step_menu(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The changes."""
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
        """The capture file to copy, and a link to the form sharing it, with
        the remote's name and keys filled in, and the capture file when it fits."""
        if user_input is not None:
            return await self.async_step_menu()
        assert self._recording is not None
        recording = Recording(self._header, self._codes, self._toggles, self._frequency, self._measured_before)
        types = self._remote.get("types")
        types = [t for t in types if isinstance(t, str)] if isinstance(types, list) else []
        text = with_types(recording.text(), types)
        url, with_captures = share_url(self._recording, [key for key, _ in self._codes], text, types)
        return self.async_show_form(
            # A capture file too long for the link has to be copied into the form
            step_id="share" if with_captures else "share_copy",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Optional(CONF_CAPTURES): TextSelector(TextSelectorConfig(multiline=True))}),
                {CONF_CAPTURES: text},
            ),
            description_placeholders={"share_url": url},
        )

    async def async_step_share_copy(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Back from sharing a remote whose capture file is copied by hand."""
        return await self.async_step_share(user_input)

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
        measured now and none before."""
        frequency, dutycycle = self._frequency, self._dutycycle()
        if self._measured["frequency"] and self._measured_before is None:
            frequency, dutycycle = self._carrier()
        return await self._async_save(frequency, dutycycle)

    async def _async_recorded(self, dutycycle: float) -> ConfigFlowResult:
        return await self._async_save(self._frequency, dutycycle)

    async def _async_save(self, frequency: int, dutycycle: float) -> ConfigFlowResult:
        """Make the remote of the keys again, save it and its captures, update
        the buttons of keys renamed or deleted, and reload the remote."""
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
