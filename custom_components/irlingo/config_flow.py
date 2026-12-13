"""Config flow: a remote and the infrared emitter to send it through. The remote
is chosen by manufacturer, optionally among those for a type of device; or
identified from a key pressed at an infrared receiver; or recorded with one,
key by key."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import json
from pathlib import Path
from statistics import median
from typing import Any

from homeassistant.components.infrared import (
    DOMAIN as INFRARED_DOMAIN,
    InfraredReceivedSignal,
    async_get_emitters,
    async_get_receivers,
    async_send_command,
    async_subscribe_receiver,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_NAME, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)
import voluptuous as vol

from .const import (
    CONF_DEVICE_TYPE,
    CONF_DUTY_CYCLE,
    CONF_FREQUENCY,
    CONF_INFRARED_EMITTER_ENTITY_ID,
    CONF_INFRARED_RECEIVER_ENTITY_ID,
    CONF_KEY,
    CONF_MANUFACTURER,
    CONF_MODEL,
    CONF_REMOTE,
    DEVICE_TYPES,
    DOMAIN,
    SHARE_URL,
)
from .device import IrlingoCommand
from .encoder import EncodeError, Remote
from .identify import load_matcher
from .record import DUTYCYCLE, FREQUENCY, RecordError, captures_text, derive_remote, received_code, same_code
from .remotes import (
    device_types,
    load_remote,
    manufacturer_carrier,
    manufacturers,
    remote_dirs,
    remote_path,
    remotes_of,
    save_own_remote,
    set_config_dir,
)

# Seconds to wait for a key press at the receiver
RECEIVE_TIMEOUT = 60
# Carrier frequencies of remotes, in Hz: receivers report none
FREQUENCIES = ["38000", "36000", "40000", "56000"]
MIN_FREQUENCY, MAX_FREQUENCY = 10000, 500000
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


def _model_name(text: str) -> str:
    """A name for a manufacturer's folder or a remote's file."""
    return "_".join(text.strip().split()).replace("/", "_").replace("\\", "_")


class IrlingoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a remote."""

    VERSION = 1

    def __init__(self) -> None:
        """Start the flow."""
        self._device_type: str | None = None
        self._manufacturer: str | None = None
        self._suggested: str | None = None
        self._receiver: str | None = None
        self._receive_task: asyncio.Task[list[int]] | None = None
        self._received: list[int] | None = None
        # identifying: the remotes (and keys) that sent every key pressed
        self._candidates: dict[str, list[str]] | None = None
        # recording: the remote's name, type and the codes of its keys
        self._recording: str | None = None
        self._recording_type = "other"
        self._codes: list[tuple[str, list[int]]] = []
        self._frequency = FREQUENCY
        # the code of every other press of keys of a remote with a toggle bit
        self._toggles: dict[str, list[int]] = {}
        # the codes received from the key being recorded, and its toggled code
        self._presses: list[list[int]] = []
        self._toggled: list[int] | None = None
        # the carrier: irlingo's usual one for the manufacturer, and the
        # frequencies and duty cycles a carrier sensor measured
        self._usual: tuple[int, float, int] = (FREQUENCY, DUTYCYCLE, 0)
        self._measured: dict[str, list[float]] = {"frequency": [], "duty": []}
        self._unsubscribe_carrier: Callable[[], None] | None = None
        # the emitter to test the recorded keys with, if any
        self._tester: str | None = None
        self._test_toggled = False
        self._tested: str | None = None
        self._saved: tuple[Path, Path] | None = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose the manufacturer, or first filter the remotes by type of
        device, or identify or record the remote with an infrared receiver."""
        set_config_dir(self.hass.config.config_dir)
        if not async_get_emitters(self.hass):
            return self.async_abort(reason="no_infrared_emitters")
        return self.async_show_menu(step_id="user", menu_options=["manufacturer", "device_type", "identify", "record"])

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

    def _receiver_schema(self) -> vol.Schema:
        return vol.Schema(
            {
                vol.Required(CONF_INFRARED_RECEIVER_ENTITY_ID): EntitySelector(
                    EntitySelectorConfig(domain=INFRARED_DOMAIN, include_entities=async_get_receivers(self.hass))
                ),
            }
        )

    def _start_receiving(self) -> asyncio.Task[list[int]]:
        """Listen to the receiver now, and return a task giving the durations of
        the next key's code it gets."""
        assert self._receiver is not None
        received: asyncio.Future[list[int]] = self.hass.loop.create_future()

        @callback
        def signal(value: InfraredReceivedSignal) -> None:
            durations = received_code(value.timings)
            if durations is not None and not received.done():
                received.set_result(durations)

        unsubscribe = async_subscribe_receiver(self.hass, self._receiver, signal)

        async def wait() -> list[int]:
            try:
                async with asyncio.timeout(RECEIVE_TIMEOUT):
                    return await received
            finally:
                unsubscribe()

        return self.hass.async_create_task(wait(), eager_start=False)

    async def _wait_for_key(self, step_id: str, next_step_id: str, action: str = "press_key") -> ConfigFlowResult:
        """Wait, showing progress, for a key pressed at the receiver; then go on
        with next_step_id, the code in self._received."""
        if self._receive_task is None:
            try:
                self._receive_task = self._start_receiving()
            except HomeAssistantError:
                return self.async_abort(reason="no_infrared_receivers")
        if not self._receive_task.done():
            return self.async_show_progress(
                step_id=step_id,
                progress_action=action,
                progress_task=self._receive_task,
                description_placeholders={"receiver": self._receiver or "", "seconds": str(RECEIVE_TIMEOUT)},
            )
        task, self._receive_task = self._receive_task, None
        try:
            self._received = task.result()
        except (TimeoutError, HomeAssistantError):
            return self.async_show_progress_done(next_step_id="no_code")
        return self.async_show_progress_done(next_step_id=next_step_id)

    async def async_step_no_code(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """No key was pressed, or the receiver went away."""
        return self.async_abort(reason="no_code", description_placeholders={"seconds": str(RECEIVE_TIMEOUT)})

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

    def _measure_carrier(self) -> None:
        """Collect what the carrier sensors of the receiver's device measure
        while keys are recorded: the sensor of device class frequency, and
        one in % named duty cycle, as irlingo's ready-made ESP32 firmware has
        with a TSMP receiver."""
        if self._unsubscribe_carrier is not None:
            self._unsubscribe_carrier()
            self._unsubscribe_carrier = None
        self._measured = {"frequency": [], "duty": []}
        registry = er.async_get(self.hass)
        receiver = registry.async_get(self._receiver or "")
        if receiver is None or receiver.device_id is None:
            return
        sensors: dict[str, str] = {}
        for entry in er.async_entries_for_device(registry, receiver.device_id):
            if entry.domain != "sensor":
                continue
            name = f"{entry.entity_id} {entry.original_name or ''} {entry.unique_id}".lower()
            if (entry.original_device_class or entry.device_class) == "frequency":
                sensors[entry.entity_id] = "frequency"
            elif entry.unit_of_measurement == "%" and "duty" in name:
                sensors[entry.entity_id] = "duty"
        if not sensors:
            return

        @callback
        def measured(event: Event[EventStateChangedData]) -> None:
            state = event.data["new_state"]
            if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                return
            try:
                value = float(state.state)
            except ValueError:
                return
            # kHz or MHz sensors are turned into Hz
            unit = str(state.attributes.get("unit_of_measurement", "Hz"))
            value *= {"kHz": 1000, "MHz": 1000000}.get(unit, 1)
            self._measured[sensors[event.data["entity_id"]]].append(value)

        self._unsubscribe_carrier = async_track_state_change_event(self.hass, list(sensors), measured)

    def _carrier(self) -> tuple[int, float]:
        """The carrier frequency, to the kHz, and the duty cycle: the median of
        those measured, else the manufacturer's usual ones."""
        frequencies = [f for f in self._measured["frequency"] if MIN_FREQUENCY <= f <= MAX_FREQUENCY]
        duties = [d for d in self._measured["duty"] if 1 <= d <= 99]
        frequency = round(median(frequencies) / 1000) * 1000 if frequencies else self._usual[0]
        dutycycle = round(median(duties)) / 100 if duties else self._usual[1]
        return frequency, dutycycle

    @callback
    def async_remove(self) -> None:
        """Stop collecting carrier measurements."""
        if self._unsubscribe_carrier is not None:
            self._unsubscribe_carrier()
            self._unsubscribe_carrier = None

    async def async_step_record_carrier(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Check the carrier frequency and duty cycle, which demodulating
        receivers do not report: those measured by a carrier sensor, else the
        ones most of irlingo's remotes of the manufacturer use; then make the
        remote."""
        assert self._recording is not None
        manufacturer = self._recording.split("/")[0]
        frequency, dutycycle = self._carrier()
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                chosen = int(float(str(user_input[CONF_FREQUENCY]).strip()))
            except ValueError:
                chosen = 0
            if not MIN_FREQUENCY <= chosen <= MAX_FREQUENCY:
                errors[CONF_FREQUENCY] = "invalid_frequency"
            else:
                self.async_remove()
                self._frequency = chosen
                return await self._make_remote(float(user_input[CONF_DUTY_CYCLE]) / 100)
        options = FREQUENCIES if str(frequency) in FREQUENCIES else [str(frequency), *FREQUENCIES]
        schema = vol.Schema(
            {
                vol.Required(CONF_FREQUENCY): SelectSelector(
                    SelectSelectorConfig(
                        options=options,
                        mode=SelectSelectorMode.DROPDOWN,
                        translation_key=CONF_FREQUENCY,
                        custom_value=True,
                        sort=False,
                    )
                ),
                vol.Required(CONF_DUTY_CYCLE): NumberSelector(
                    NumberSelectorConfig(min=10, max=90, step=1, unit_of_measurement="%", mode=NumberSelectorMode.BOX)
                ),
            }
        )
        suggested = {CONF_FREQUENCY: str(frequency), CONF_DUTY_CYCLE: round(dutycycle * 100)}
        measured = len(self._measured["frequency"])
        return self.async_show_form(
            step_id="record_carrier_measured" if measured else "record_carrier",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or suggested),
            errors=errors,
            description_placeholders={
                "manufacturer": manufacturer,
                "count": str(self._usual[2]),
                "frequency": str(frequency),
                "duty_cycle": str(round(dutycycle * 100)),
                "measured": str(measured),
            },
        )

    async def async_step_record_carrier_measured(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The carrier form, filled in with what was measured."""
        return await self.async_step_record_carrier(user_input)

    async def async_step_record_press(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Wait for the next key pressed on the remote."""
        if self._receive_task is None:
            self._presses = []
        return await self._wait_for_key("record_press", "record_pressed")

    async def async_step_record_again(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Wait for the same key pressed again."""
        return await self._wait_for_key("record_again", "record_pressed", "press_again")

    async def async_step_record_pressed(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Compare the presses of a key. Two the same give its code. When they
        differ, a third press tells: the same as the first is a remote with a
        toggle bit (RC5, RC6) sending two codes in turn; the same as the
        second means the first was received in part."""
        if self._received is not None:
            self._presses.append(self._received)
            self._received = None
        presses = self._presses
        if len(presses) == 1 or (len(presses) == 2 and not same_code(presses[0], presses[1])):
            return await self.async_step_record_again()
        self._toggled = None
        if len(presses) == 2:
            code = presses[0]
        elif same_code(presses[2], presses[0]) and not same_code(presses[2], presses[1]):
            code, self._toggled = presses[0], presses[1]
        elif same_code(presses[2], presses[1]):
            code = presses[1]
        else:
            self._presses = []
            return await self.async_step_record_unclear()
        self._presses = [code]
        return await self.async_step_record_key()

    async def async_step_record_unclear(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Three presses of a key sent three codes: record it again."""
        return self.async_show_menu(
            step_id="record_unclear",
            menu_options=["record_press", "record_finish"] if self._codes else ["record_press"],
        )

    async def async_step_record_key(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Name the key just pressed."""
        errors: dict[str, str] = {}
        if user_input is not None and self._presses:
            key = user_input[CONF_KEY].strip()
            if not key:
                errors[CONF_KEY] = "invalid_key"
            elif any(key == name for name, _ in self._codes):
                errors[CONF_KEY] = "key_exists"
            else:
                self._codes.append((key, self._presses[0]))
                if self._toggled is not None:
                    self._toggles[key] = self._toggled
                self._presses, self._toggled = [], None
                return await self.async_step_record_next()
        return self.async_show_form(
            step_id="record_key",
            data_schema=vol.Schema({vol.Required(CONF_KEY): TextSelector()}),
            errors=errors,
            description_placeholders={"count": str(len(self._codes) + 1)},
        )

    def _record_menu(self) -> list[str]:
        """What to do after a key is recorded."""
        return ["record_press", "record_test", "record_finish"] if self._tester else ["record_press", "record_finish"]

    async def async_step_record_next(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Record another key, test the keys, or make the remote."""
        return self.async_show_menu(
            step_id="record_next",
            menu_options=self._record_menu(),
            description_placeholders={"count": str(len(self._codes)), "keys": ", ".join(k for k, _ in self._codes)},
        )

    async def async_step_record_test(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Send a recorded key through the test emitter, as the remote made of
        the keys recorded so far sends it."""
        assert self._tester is not None
        errors: dict[str, str] = {}
        placeholders = {"error": ""}
        keys = [key for key, _ in self._codes]
        if user_input is not None and user_input[CONF_KEY] in keys:
            key = user_input[CONF_KEY]
            try:
                text = await self.hass.async_add_executor_job(
                    derive_remote, self._codes, "test", ["other"], self._carrier()[0], self._toggles
                )
                remote = Remote(json.loads(text), "test")
                toggled = self._test_toggled and remote.has_toggle
                command = IrlingoCommand(remote.timings(remote.encode({"key": key}, toggled)), remote.frequency)
                await async_send_command(self.hass, self._tester, command)
            except RecordError as err:
                errors["base"] = "cannot_derive"
                placeholders["error"] = str(err)
            except (EncodeError, HomeAssistantError) as err:
                errors["base"] = "cannot_send"
                placeholders["error"] = str(err)
            else:
                self._test_toggled = not self._test_toggled
                self._tested = key
                return await self.async_step_record_tested()
        schema = vol.Schema(
            {
                vol.Required(CONF_KEY, default=self._tested if self._tested in keys else keys[-1]): SelectSelector(
                    SelectSelectorConfig(options=keys, mode=SelectSelectorMode.DROPDOWN, sort=False)
                )
            }
        )
        return self.async_show_form(
            step_id="record_test",
            data_schema=schema,
            errors=errors,
            description_placeholders={**placeholders, "emitter": self._tester},
        )

    async def async_step_record_tested(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """A key was sent: test another, record more, or make the remote."""
        return self.async_show_menu(
            step_id="record_tested",
            menu_options=self._record_menu(),
            description_placeholders={"key": self._tested or "", "emitter": self._tester or ""},
        )

    async def async_step_record_finish(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Check the carrier, then make the remote."""
        return await self.async_step_record_carrier()

    async def _make_remote(self, dutycycle: float) -> ConfigFlowResult:
        """Make the remote from the keys recorded, save it and choose the emitter."""
        assert self._recording is not None
        manufacturer, model = self._recording.split("/")
        description = f"{manufacturer} {model}, recorded in Home Assistant"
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
        measured = None
        if self._measured["frequency"]:
            measured = (
                round(median(self._measured["frequency"])),
                round(median(self._measured["duty"]) / 100, 2) if self._measured["duty"] else dutycycle,
            )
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

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change the infrared emitter a remote sends through, e.g. after replacing it."""
        entry = self._get_reconfigure_entry()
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
