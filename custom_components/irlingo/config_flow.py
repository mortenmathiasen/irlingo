"""Config flow: a remote and the infrared emitter to send it through. The remote
is chosen by manufacturer, optionally among those for a type of device; or
identified from a key pressed at an infrared receiver; or recorded with one,
key by key."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from homeassistant.components.infrared import (
    DOMAIN as INFRARED_DOMAIN,
    async_get_emitters,
    async_get_receivers,
)
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_NAME, STATE_UNAVAILABLE
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
import voluptuous as vol

from .const import (
    CONF_DEVICE_TYPE,
    CONF_INFRARED_EMITTER_ENTITY_ID,
    CONF_INFRARED_RECEIVER_ENTITY_ID,
    CONF_MANUFACTURER,
    CONF_MODEL,
    CONF_REMOTE,
    DEVICE_TYPES,
    DOMAIN,
    SHARE_URL,
)
from .encoder import EncodeError
from .identify import load_matcher
from .options_flow import IrlingoOptionsFlow
from .raspberry_pi import (
    CONF_FINGERPRINT,
    CONF_HOST,
    CONF_HOST_KEY,
    CONF_PI,
    CONF_PORT,
    CONF_PRIVATE_KEY,
    CONF_TOKEN,
    CONF_TRANSPORT,
    CONF_USERNAME,
    SERVE,
    SERVE_PORT,
    SSH,
    SSH_PORT,
    PiError,
    ServeTransport,
    SshTransport,
    ssh_key,
)
from .record import (
    DUTYCYCLE,
    FREQUENCY,
    RecordError,
    SettingsRecording,
    captures_text,
    derive_remote,
    derive_settings_remote,
)
from .recording import RecordingSteps
from .remotes import (
    device_types,
    has_keys,
    load_remote,
    manufacturer_carrier,
    manufacturers,
    own_recording,
    remote_dirs,
    remote_path,
    remotes_of,
    save_own_remote,
    set_config_dir,
)

# Remotes an identification offers at most
MATCHES_SHOWN = 50


def _matches(directories: list[Path], durations: list[int]) -> list[tuple[str, str | None]]:
    """The remotes that send a code, given as the durations of its marks and
    spaces, and the key that sends it."""
    timings = [duration if i % 2 == 0 else -duration for i, duration in enumerate(durations)]
    found: list[tuple[str, str | None]] = []
    for name, number in load_matcher(directories).match(timings):
        key = None
        if number is not None:
            try:
                key = list(load_remote(name).features["key"])[number]
            except (EncodeError, KeyError, IndexError):
                continue
        found.append((name, key))
    return found


# the integrations that provide infrared emitters and receivers, by name
PROVIDERS = {"esphome": "ESPHome", DOMAIN: "Raspberry Pi", "broadlink": "Broadlink"}


def _model_name(text: str) -> str:
    """A name for a manufacturer's folder or a remote's file."""
    return "_".join(text.strip().split()).replace("/", "_").replace("\\", "_")


class IrlingoConfigFlow(RecordingSteps, ConfigFlow, domain=DOMAIN):
    """Add a remote."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> IrlingoOptionsFlow:
        """Change a recorded remote."""
        return IrlingoOptionsFlow()

    @classmethod
    @callback
    def async_supports_options_flow(cls, config_entry: ConfigEntry) -> bool:
        """Remotes recorded in Home Assistant, or made from captures of the
        user's own, can be changed; irlingo's remotes with keys improved."""
        if CONF_REMOTE not in config_entry.data:
            return False  # a Raspberry Pi
        if own_recording(config_entry.data[CONF_REMOTE]) is not None:
            return True
        # not from the loaded remote: Home Assistant asks once, maybe before
        # the entry is set up, and keeps the answer
        return has_keys(config_entry.data[CONF_REMOTE])

    def __init__(self) -> None:
        """Start the flow."""
        self._init_recording()
        self._device_type: str | None = None
        self._manufacturer: str | None = None
        self._suggested: str | None = None
        # identifying: the remotes (and keys) that sent every key pressed
        self._candidates: dict[str, list[str]] | None = None
        # recording: the type of device
        self._recording_type = "other"
        self._saved: tuple[Path, Path] | None = None
        # a Raspberry Pi: how to reach irlingo on it
        self._pi: dict[str, Any] = {}
        self._authorized_key = ""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The infrared emitters and receivers Home Assistant has: add a remote
        that uses them, or a Raspberry Pi as another."""
        set_config_dir(self.hass.config.config_dir)
        emitters = async_get_emitters(self.hass)
        return self.async_show_menu(
            step_id="user",
            menu_options=(["add_remote"] if emitters else []) + ["raspberry_pi"],
            description_placeholders={
                "emitters": self._listed(emitters),
                "receivers": self._listed(async_get_receivers(self.hass)),
            },
        )

    def _listed(self, entity_ids: list[str]) -> str:
        """The entities as a Markdown list, each with the integration that
        provides it; "none" without any."""
        registry = er.async_get(self.hass)
        lines = []
        for entity_id in sorted(entity_ids):
            state = self.hass.states.get(entity_id)
            name = state.name if state is not None else entity_id
            entry = registry.async_get(entity_id)
            platform = entry.platform if entry is not None else ""
            via = PROVIDERS.get(platform)
            line = f"- {name}" + (f" ({via})" if via else "")
            if state is None or state.state == STATE_UNAVAILABLE:
                line += ", unavailable"
            lines.append(line)
        return "\n".join(lines) if lines else "- none"

    async def async_step_add_remote(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose the manufacturer, or first filter the remotes by type of
        device, or identify or record the remote with an infrared receiver."""
        return self.async_show_menu(
            step_id="add_remote", menu_options=["manufacturer", "device_type", "identify", "record"]
        )

    async def async_step_raspberry_pi(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Add a Raspberry Pi with irlingo as an infrared emitter and receiver."""
        return self.async_show_menu(step_id="raspberry_pi", menu_options=["pi_ssh", "pi_serve"])

    async def async_step_pi_ssh(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The Pi's address and user for SSH."""
        if user_input is not None:
            private_key, line = await self.hass.async_add_executor_job(ssh_key)
            self._pi = {
                CONF_TRANSPORT: SSH,
                CONF_HOST: user_input[CONF_HOST].strip(),
                CONF_PORT: int(user_input[CONF_PORT]),
                CONF_USERNAME: user_input[CONF_USERNAME].strip(),
                CONF_PRIVATE_KEY: private_key,
            }
            self._authorized_key = line
            return await self.async_step_pi_ssh_key()
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): TextSelector(),
                vol.Required(CONF_USERNAME, default="pi"): TextSelector(),
                vol.Required(CONF_PORT, default=SSH_PORT): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
            }
        )
        return self.async_show_form(step_id="pi_ssh", data_schema=schema)

    async def async_step_pi_ssh_key(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the line for the Pi's authorized_keys, then connect."""
        errors: dict[str, str] = {}
        placeholders = {
            "authorized_key": self._authorized_key,
            "host": self._pi[CONF_HOST],
            "username": self._pi[CONF_USERNAME],
            "error": "",
        }
        if user_input is not None:
            transport = SshTransport(self._pi)
            try:
                version = await transport.version()
            except PiError as err:
                errors["base"] = "pi_cannot_connect"
                placeholders["error"] = str(err)
            else:
                self._pi[CONF_HOST_KEY] = transport.host_key
                return await self._async_create_pi(version)
            finally:
                await transport.close()
        return self.async_show_form(
            step_id="pi_ssh_key", data_schema=vol.Schema({}), errors=errors, description_placeholders=placeholders
        )

    async def async_step_pi_serve(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The address of a Pi running irlingo --serve, and its token."""
        errors: dict[str, str] = {}
        placeholders = {"error": ""}
        if user_input is not None:
            self._pi = {
                CONF_TRANSPORT: SERVE,
                CONF_HOST: user_input[CONF_HOST].strip(),
                CONF_PORT: int(user_input[CONF_PORT]),
                CONF_TOKEN: user_input[CONF_TOKEN].strip(),
            }
            result = await self._async_check_serve(errors, placeholders)
            if result is not None:
                return result
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): TextSelector(),
                vol.Required(CONF_PORT, default=SERVE_PORT): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
                vol.Required(CONF_TOKEN): TextSelector(),
            }
        )
        return self.async_show_form(
            step_id="pi_serve",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        """A Pi announcing irlingo --serve on the network."""
        host = str(discovery_info.ip_address)
        port = discovery_info.port or SERVE_PORT
        await self.async_set_unique_id(discovery_info.hostname.removesuffix(".").removesuffix(".local"))
        for entry in self._async_current_entries(include_ignore=False):
            pi = entry.data.get(CONF_PI)
            if entry.unique_id == self.unique_id and pi is not None:
                if pi[CONF_TRANSPORT] == SERVE and (pi[CONF_HOST], pi.get(CONF_PORT)) != (host, port):
                    # the Pi got another address
                    self.hass.config_entries.async_update_entry(
                        entry, data={CONF_PI: pi | {CONF_HOST: host, CONF_PORT: port}}
                    )
                    self.hass.config_entries.async_schedule_reload(entry.entry_id)
                return self.async_abort(reason="already_configured")
        self._abort_if_unique_id_configured()
        self._pi = {CONF_TRANSPORT: SERVE, CONF_HOST: host, CONF_PORT: port}
        self.context["title_placeholders"] = {"name": self.unique_id or host}
        return await self.async_step_pi_serve_token()

    async def async_step_pi_serve_token(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The token of a Pi found on the network."""
        errors: dict[str, str] = {}
        placeholders = {"name": self.unique_id or self._pi[CONF_HOST], "host": self._pi[CONF_HOST], "error": ""}
        if user_input is not None:
            self._pi[CONF_TOKEN] = user_input[CONF_TOKEN].strip()
            result = await self._async_check_serve(errors, placeholders)
            if result is not None:
                return result
        return self.async_show_form(
            step_id="pi_serve_token",
            data_schema=vol.Schema({vol.Required(CONF_TOKEN): TextSelector()}),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def _async_check_serve(self, errors: dict[str, str], placeholders: dict[str, str]) -> ConfigFlowResult | None:
        """Ask irlingo --serve for its version; the new entry when it answers."""
        transport = ServeTransport(self._pi, async_get_clientsession(self.hass))
        try:
            version = await transport.version()
        except PiError as err:
            errors["base"] = "pi_cannot_connect"
            placeholders["error"] = str(err)
            return None
        if transport.fingerprint:
            self._pi[CONF_FINGERPRINT] = transport.fingerprint
        return await self._async_create_pi(version)

    async def _async_create_pi(self, version: str) -> ConfigFlowResult:
        """The Raspberry Pi's entry, irlingo on it answering with version."""
        if self.unique_id is None:
            await self.async_set_unique_id(self._pi[CONF_HOST])
        self._abort_if_unique_id_configured(updates={CONF_PI: self._pi})
        name = self.unique_id or self._pi[CONF_HOST]
        if CONF_FINGERPRINT in self._pi:
            # the certificate kept, for comparing with `irlingo --fingerprint`
            return self.async_create_entry(
                title=f"Raspberry Pi {name}",
                data={CONF_PI: self._pi},
                description="pi_serve",
                description_placeholders={"fingerprint": self._pi[CONF_FINGERPRINT]},
            )
        return self.async_create_entry(title=f"Raspberry Pi {name}", data={CONF_PI: self._pi})

    async def async_step_device_type(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose the type of device the remote is for."""
        options = await self.hass.async_add_executor_job(device_types)
        if user_input is not None and user_input[CONF_DEVICE_TYPE] in options:
            self._device_type = user_input[CONF_DEVICE_TYPE]
            return await self.async_step_manufacturer()
        schema = vol.Schema(
            {
                vol.Required(CONF_DEVICE_TYPE): SelectSelector(
                    SelectSelectorConfig(
                        options=options,
                        mode=SelectSelectorMode.LIST,
                        translation_key=CONF_DEVICE_TYPE,
                        sort=False,
                    )
                )
            }
        )
        return self.async_show_form(step_id="device_type", data_schema=schema)

    async def async_step_manufacturer(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose the manufacturer: any, or one with remotes of the type chosen."""
        options = await self.hass.async_add_executor_job(manufacturers, self._device_type)
        if user_input is not None and user_input[CONF_MANUFACTURER] in options:
            self._manufacturer = user_input[CONF_MANUFACTURER]
            return await self.async_step_remote()
        schema = vol.Schema(
            {
                vol.Required(CONF_MANUFACTURER): SelectSelector(
                    SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN, sort=False)
                )
            }
        )
        return self.async_show_form(step_id="manufacturer", data_schema=schema)

    async def async_step_remote(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose the remote (of the type chosen, if any), the emitter and the name."""
        assert self._manufacturer is not None
        options = await self.hass.async_add_executor_job(remotes_of, self._manufacturer, self._device_type)
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input[CONF_REMOTE]
            try:
                remote = await self.hass.async_add_executor_job(load_remote, name)
            except EncodeError:
                errors[CONF_REMOTE] = "cannot_load"
            else:
                if not remote.features:
                    errors[CONF_REMOTE] = "cannot_load"
            if name not in options:
                errors[CONF_REMOTE] = "cannot_load"
            if not errors:
                title = user_input.get(CONF_NAME) or name
                data = {
                    CONF_REMOTE: name,
                    CONF_INFRARED_EMITTER_ENTITY_ID: user_input[CONF_INFRARED_EMITTER_ENTITY_ID],
                }
                # Home Assistant asks for the new entry's options in its event
                # loop: read the remote here, out of it, and keep the answer
                await self.hass.async_add_executor_job(has_keys, name)
                if self._saved is not None and name == self._recording:
                    remote_file, capture_file = self._saved
                    return self.async_create_entry(
                        title=title,
                        data=data,
                        description="recorded",
                        description_placeholders={
                            "remote_file": str(remote_file),
                            "capture_file": str(capture_file),
                            "share_url": SHARE_URL,
                        },
                    )
                return self.async_create_entry(title=title, data=data)
        schema = vol.Schema(
            {
                vol.Required(CONF_REMOTE): SelectSelector(
                    SelectSelectorConfig(
                        options=[{"value": name, "label": name.split("/", 1)[1]} for name in options],
                        mode=SelectSelectorMode.DROPDOWN,
                        sort=False,
                    )
                ),
                vol.Required(CONF_INFRARED_EMITTER_ENTITY_ID): EntitySelector(
                    EntitySelectorConfig(domain=INFRARED_DOMAIN, include_entities=async_get_emitters(self.hass))
                ),
                vol.Optional(CONF_NAME): TextSelector(),
            }
        )
        suggested = user_input or ({CONF_REMOTE: self._suggested} if self._suggested in options else {})
        if not user_input and self._tester:
            suggested[CONF_INFRARED_EMITTER_ENTITY_ID] = self._tester
        return self.async_show_form(
            step_id="remote",
            data_schema=self.add_suggested_values_to_schema(schema, suggested),
            errors=errors,
            description_placeholders={"manufacturer": self._manufacturer},
        )

    # ---------------------------------------------------- an infrared receiver

    # ------------------------------------------------------------ identifying

    async def async_step_identify(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose the infrared receiver to identify the remote with."""
        if not async_get_receivers(self.hass):
            return self.async_abort(reason="no_infrared_receivers")
        if user_input is not None:
            self._receiver = user_input[CONF_INFRARED_RECEIVER_ENTITY_ID]
            self._candidates = None
            return await self.async_step_identify_press()
        return self.async_show_form(step_id="identify", data_schema=self._receiver_schema())

    async def async_step_identify_press(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Wait for a key pressed on the remote."""
        return await self._wait_for_key("identify_press", "identify_found")

    async def async_step_identify_found(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The remotes that send the code; each key pressed narrows them down."""
        if self._received is not None:
            timings, self._received = self._received, None
            found = await self.hass.async_add_executor_job(_matches, remote_dirs(), timings)
            keys: dict[str, list[str]] = {}
            for name, key in found:
                known = keys.setdefault(name, list((self._candidates or {}).get(name, [])))
                if key is not None and key not in known:
                    known.append(key)
            if self._candidates is not None:
                keys = {name: value for name, value in keys.items() if name in self._candidates}
            if not keys:
                return self.async_abort(reason="no_match")
            self._candidates = keys
        assert self._candidates is not None
        shown = ", ".join(list(self._candidates)[:10]) + (", …" if len(self._candidates) > 10 else "")
        return self.async_show_menu(
            step_id="identify_found",
            menu_options=["identify_choose", "identify_press"],
            description_placeholders={"count": str(len(self._candidates)), "remotes": shown},
        )

    async def async_step_identify_choose(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose one of the remotes found."""
        assert self._candidates is not None
        if user_input is not None and user_input[CONF_REMOTE] in self._candidates:
            name = user_input[CONF_REMOTE]
            self._manufacturer = name.split("/", 1)[0]
            self._suggested = name
            return await self.async_step_remote()
        options = [
            {"value": name, "label": f"{name} ({', '.join(keys)})" if keys else name}
            for name, keys in list(self._candidates.items())[:MATCHES_SHOWN]
        ]
        schema = vol.Schema(
            {
                vol.Required(CONF_REMOTE): SelectSelector(
                    SelectSelectorConfig(options=options, mode=SelectSelectorMode.LIST, sort=False)
                )
            }
        )
        return self.async_show_form(step_id="identify_choose", data_schema=schema)

    # -------------------------------------------------------------- recording

    async def async_step_record(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Name the remote to record, and choose the receiver, the carrier
        frequency and, to test the keys, an emitter."""
        if not async_get_receivers(self.hass):
            return self.async_abort(reason="no_infrared_receivers")
        errors: dict[str, str] = {}
        if user_input is not None:
            manufacturer = _model_name(user_input[CONF_MANUFACTURER]).lower()
            model = _model_name(user_input[CONF_MODEL])
            name = f"{manufacturer}/{model}"
            if not manufacturer or not model or manufacturer in (".", "..") or model in (".", ".."):
                errors["base"] = "invalid_name"
            elif await self.hass.async_add_executor_job(remote_path, name) is not None:
                errors[CONF_MODEL] = "remote_exists"
            else:
                self._receiver = user_input[CONF_INFRARED_RECEIVER_ENTITY_ID]
                self._recording = name
                self._recording_type = user_input[CONF_DEVICE_TYPE]
                self._tester = user_input.get(CONF_INFRARED_EMITTER_ENTITY_ID) or None
                self._codes = []
                self._toggles = {}
                self._usual = await self.hass.async_add_executor_job(
                    manufacturer_carrier, manufacturer, FREQUENCY, DUTYCYCLE
                )
                self._measure_carrier()
                if self._recording_type == "climate":
                    return await self.async_step_record_climate()
                return await self.async_step_record_press()
        schema = self._receiver_schema().extend(
            {
                vol.Required(CONF_MANUFACTURER): TextSelector(),
                vol.Required(CONF_MODEL): TextSelector(),
                vol.Required(CONF_DEVICE_TYPE, default="other"): SelectSelector(
                    SelectSelectorConfig(
                        options=DEVICE_TYPES,
                        mode=SelectSelectorMode.DROPDOWN,
                        translation_key=CONF_DEVICE_TYPE,
                        sort=False,
                    )
                ),
                vol.Optional(CONF_INFRARED_EMITTER_ENTITY_ID): EntitySelector(
                    EntitySelectorConfig(domain=INFRARED_DOMAIN, include_entities=async_get_emitters(self.hass))
                ),
            }
        )
        return self.async_show_form(
            step_id="record",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
        )

    async def async_step_record_climate(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """What the air conditioner's remote can set; then record its
        settings, one state at a time."""
        errors: dict[str, str] = {}
        if user_input is not None:
            states = self._settings_plan(user_input)
            if not states:
                errors["base"] = "invalid_settings"
            else:
                assert self._recording is not None
                manufacturer, model = self._recording.split("/")
                header = (
                    f"{manufacturer} {model}, recorded in Home Assistant, with irlingo's Home Assistant integration"
                )
                self._settings = SettingsRecording(header)
                self._start_settings(states)
                return await self.async_step_record_setting()
        return self.async_show_form(
            step_id="record_climate",
            data_schema=self.add_suggested_values_to_schema(self._settings_schema(), user_input or {}),
            errors=errors,
        )

    async def _async_recorded(self, dutycycle: float) -> ConfigFlowResult:
        """Make the remote from the keys recorded, save it and choose the emitter."""
        assert self._recording is not None
        manufacturer, model = self._recording.split("/")
        description = f"{manufacturer} {model}, recorded in Home Assistant"
        if self._settings is not None:
            return await self._async_recorded_settings(description, dutycycle)
        try:
            text = await self.hass.async_add_executor_job(
                derive_remote,
                self._codes,
                description,
                [self._recording_type],
                self._frequency,
                self._toggles,
                dutycycle,
            )
        except RecordError as err:
            return self.async_abort(reason="cannot_derive", description_placeholders={"error": str(err)})
        measured = self._measured_carrier(dutycycle)
        captures = captures_text(
            self._codes,
            f"{description}, with irlingo's Home Assistant integration",
            self._frequency,
            self._toggles,
            measured,
        )
        self._saved = await self.hass.async_add_executor_job(save_own_remote, self._recording, text, captures)
        self._manufacturer = manufacturer
        self._device_type = None
        self._suggested = self._recording
        return await self.async_step_remote()

    async def _async_recorded_settings(self, description: str, dutycycle: float) -> ConfigFlowResult:
        """Make an air conditioner's remote from its recorded settings."""
        assert self._recording is not None and self._settings is not None
        self.async_remove()
        try:
            text = await self.hass.async_add_executor_job(
                derive_settings_remote, self._settings.states, description, self._frequency, dutycycle
            )
        except RecordError as err:
            return self.async_abort(reason="cannot_derive", description_placeholders={"error": str(err)})
        self._settings.frequency = self._frequency
        self._settings.measured = self._measured_carrier(dutycycle)
        self._saved = await self.hass.async_add_executor_job(
            save_own_remote, self._recording, text, self._settings.text()
        )
        self._manufacturer = self._recording.split("/")[0]
        self._device_type = None
        self._suggested = self._recording
        self._settings = None
        return await self.async_step_remote()

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change the infrared emitter a remote sends through, e.g. after replacing it."""
        entry = self._get_reconfigure_entry()
        if CONF_PI in entry.data:
            return self.async_abort(reason="pi_reconfigure")
        emitters = async_get_emitters(self.hass)
        if not emitters:
            return self.async_abort(reason="no_infrared_emitters")
        if user_input is not None:
            return self.async_update_reload_and_abort(
                entry,
                data_updates={CONF_INFRARED_EMITTER_ENTITY_ID: user_input[CONF_INFRARED_EMITTER_ENTITY_ID]},
            )
        schema = vol.Schema(
            {
                vol.Required(CONF_INFRARED_EMITTER_ENTITY_ID): EntitySelector(
                    EntitySelectorConfig(domain=INFRARED_DOMAIN, include_entities=emitters)
                ),
            }
        )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                schema, {CONF_INFRARED_EMITTER_ENTITY_ID: entry.data[CONF_INFRARED_EMITTER_ENTITY_ID]}
            ),
            description_placeholders={"remote": entry.data[CONF_REMOTE]},
        )
