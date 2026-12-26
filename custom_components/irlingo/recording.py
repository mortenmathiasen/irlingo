"""The steps of recording a remote with an infrared receiver, shared by the
config flow, which records a new remote, and the options flow, which changes
or improves one: each key pressed twice (three times when the presses
differ), named, and optionally sent to the device to test it; or, for an air
conditioner, its settings one state at a time (settings.py), the code
received last before Next counting; then the carrier, measured by a carrier
sensor or else the manufacturer's usual one."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import json
from statistics import median
from typing import Any

from homeassistant.components.infrared import (
    DOMAIN as INFRARED_DOMAIN,
    InfraredReceivedSignal,
    async_get_receivers,
    async_send_command,
    async_subscribe_receiver,
)
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.data_entry_flow import FlowHandler
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.selector import (
    BooleanSelector,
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

from .const import CONF_DUTY_CYCLE, CONF_FREQUENCY, CONF_INFRARED_RECEIVER_ENTITY_ID, CONF_KEY
from .device import IrlingoCommand
from .encoder import EncodeError, Remote
from .record import (
    DUTYCYCLE,
    FREQUENCY,
    SETTINGS,
    RecordError,
    SettingsRecording,
    derive_remote,
    describe,
    fuller,
    received_code,
    received_settings,
    same_key,
)
from .settings import FANS, MODES, fans, plan, temperatures

# Seconds to wait for a key press at the receiver
RECEIVE_TIMEOUT = 60
# The fields of an air conditioner remote's settings form
CONF_MODES = "modes"
CONF_POWER = "power"
CONF_MIN_TEMPERATURE = "min_temperature"
CONF_MAX_TEMPERATURE = "max_temperature"
CONF_TEMPERATURE_STEP = "temperature_step"
CONF_FANS = "fans"
# Carrier frequencies of remotes, in Hz: receivers report none
FREQUENCIES = ["38000", "36000", "40000", "56000"]
MIN_FREQUENCY, MAX_FREQUENCY = 10000, 500000


def carrier_schema(frequency: int) -> vol.Schema:
    """The carrier frequency, chosen or typed, and the duty cycle in %."""
    options = FREQUENCIES if str(frequency) in FREQUENCIES else [str(frequency), *FREQUENCIES]
    return vol.Schema(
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


class RecordingSteps(FlowHandler):
    """Recording keys, in a config or options flow. A flow using it calls
    _init_recording first, and gives _async_recorded, which makes the remote
    once the carrier is chosen."""

    hass: HomeAssistant

    def _init_recording(self) -> None:
        """Nothing recorded yet."""
        self._receiver: str | None = None
        self._receive_task: asyncio.Task[list[int]] | None = None
        self._received: list[int] | None = None
        # the remote's name and the codes of its keys
        self._recording: str | None = None
        self._codes: list[tuple[str, list[int]]] = []
        self._frequency = FREQUENCY
        # the code of every other press of keys of a remote with a toggle bit
        self._toggles: dict[str, list[int]] = {}
        # the codes received from the key being recorded, and its toggled code
        self._presses: list[list[int]] = []
        self._toggled: list[int] | None = None
        # the key being recorded again, if any
        self._rerecording: str | None = None
        # the carrier: irlingo's usual one for the manufacturer, and the
        # frequencies and duty cycles a carrier sensor measured
        self._usual: tuple[int, float, int] = (FREQUENCY, DUTYCYCLE, 0)
        self._measured: dict[str, list[float]] = {"frequency": [], "duty": []}
        self._unsubscribe_carrier: Callable[[], None] | None = None
        # the emitter to test the recorded keys with, if any
        self._tester: str | None = None
        self._test_toggled = False
        self._tested: str | None = None
        # the measured carrier frequency is rounded to this many Hz
        self._carrier_step = 1000
        # a key named again replaces the code recorded for it (improving a remote)
        self._replace_keys = False
        # an air conditioner's settings: the codes recorded, the states to
        # record in turn, and the code the receiver got last
        self._settings: SettingsRecording | None = None
        self._plan: list[dict[str, str]] = []
        self._plan_index = 0
        self._last_code: list[int] | None = None
        self._unsubscribe_codes: Callable[[], None] | None = None
        self._warned = False

    def _suggest_key(self, code: list[int]) -> tuple[str | None, str]:
        """A name for a key just recorded, and a note about its code."""
        return None, ""

    async def _async_recorded(self, dutycycle: float) -> ConfigFlowResult:
        """Make the remote of the keys recorded, at self._frequency and this
        duty cycle."""
        raise NotImplementedError

    async def _async_finish_recording(self) -> ConfigFlowResult:
        """Done recording keys: check the carrier."""
        return await self.async_step_record_carrier()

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
        step = self._carrier_step
        frequency = round(median(frequencies) / step) * step if frequencies else self._usual[0]
        dutycycle = round(median(duties)) / 100 if duties else self._usual[1]
        return frequency, dutycycle

    def _measured_carrier(self, dutycycle: float) -> tuple[int, float] | None:
        """The median carrier frequency and duty cycle measured, for the
        captures; None when nothing was measured."""
        if not self._measured["frequency"]:
            return None
        duty = round(median(self._measured["duty"]) / 100, 2) if self._measured["duty"] else dutycycle
        return round(median(self._measured["frequency"])), duty

    @callback
    def async_remove(self) -> None:
        """Stop collecting carrier measurements and codes."""
        if self._unsubscribe_carrier is not None:
            self._unsubscribe_carrier()
            self._unsubscribe_carrier = None
        self._stop_listening()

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
                return await self._async_recorded(float(user_input[CONF_DUTY_CYCLE]) / 100)
        schema = carrier_schema(frequency)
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
        if len(presses) == 1 or (len(presses) == 2 and not same_key(presses[0], presses[1])):
            return await self.async_step_record_again()
        self._toggled = None
        if len(presses) == 2:
            code = fuller(presses[0], presses[1])
        elif same_key(presses[2], presses[0]) and not same_key(presses[2], presses[1]):
            code, self._toggled = fuller(presses[0], presses[2]), presses[1]
        elif same_key(presses[2], presses[1]):
            code = fuller(presses[1], presses[2])
        else:
            self._presses = []
            return await self.async_step_record_unclear()
        self._presses = [code]
        if self._rerecording is not None:
            # A key recorded again keeps its name
            key = self._rerecording
            self._codes = [(name, code if name == key else old) for name, old in self._codes]
            self._toggles.pop(key, None)
            if self._toggled is not None:
                self._toggles[key] = self._toggled
            self._presses, self._toggled = [], None
            return await self._async_finish_recording()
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
            elif any(key == name for name, _ in self._codes) and not self._replace_keys:
                errors[CONF_KEY] = "key_exists"
            else:
                self._codes = [(name, code) for name, code in self._codes if name != key]
                self._codes.append((key, self._presses[0]))
                self._toggles.pop(key, None)
                if self._toggled is not None:
                    self._toggles[key] = self._toggled
                self._presses, self._toggled = [], None
                return await self.async_step_record_next()
        suggestion, note = self._suggest_key(self._presses[0]) if self._presses else (None, "")
        return self.async_show_form(
            step_id="record_key",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_KEY): TextSelector()}),
                user_input or ({CONF_KEY: suggestion} if suggestion else {}),
            ),
            errors=errors,
            description_placeholders={"count": str(len(self._codes) + 1), "note": note},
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
        """Done recording keys."""
        return await self._async_finish_recording()

    # ------------------------------------------------- an air conditioner's settings

    async def _async_finish_settings(self) -> ConfigFlowResult:
        """Done recording settings: check the carrier."""
        return await self.async_step_record_carrier()

    def _settings_schema(self) -> vol.Schema:
        """What an air conditioner's remote can set."""
        return vol.Schema(
            {
                vol.Required(CONF_MODES, default=["heat", "cool"]): SelectSelector(
                    SelectSelectorConfig(
                        options=[m.lower() for m in MODES],
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                        translation_key=CONF_MODES,
                        sort=False,
                    )
                ),
                vol.Required(CONF_POWER, default=True): BooleanSelector(),
                vol.Required(CONF_MIN_TEMPERATURE, default=16): NumberSelector(
                    NumberSelectorConfig(min=0, max=40, step=0.5, unit_of_measurement="°C", mode=NumberSelectorMode.BOX)
                ),
                vol.Required(CONF_MAX_TEMPERATURE, default=30): NumberSelector(
                    NumberSelectorConfig(min=0, max=40, step=0.5, unit_of_measurement="°C", mode=NumberSelectorMode.BOX)
                ),
                vol.Required(CONF_TEMPERATURE_STEP, default="1"): SelectSelector(
                    SelectSelectorConfig(options=["1", "0.5"], mode=SelectSelectorMode.LIST)
                ),
                vol.Optional(CONF_FANS, default=FANS): TextSelector(),
            }
        )

    def _settings_plan(self, user_input: dict[str, Any]) -> list[dict[str, str]]:
        """The states to record for what the remote can set; empty when the
        form is wrong."""
        temps = temperatures(
            float(user_input[CONF_MIN_TEMPERATURE]),
            float(user_input[CONF_MAX_TEMPERATURE]),
            float(user_input[CONF_TEMPERATURE_STEP]),
        )
        if not temps or len(temps) > 60:
            return []
        chosen = {m.upper() for m in user_input[CONF_MODES]}
        modes = [m for m in MODES if m in chosen]
        power = bool(user_input[CONF_POWER])
        # Without an on/off button, off is one of the modes
        return plan(modes if power else [*modes, "OFF"], temps, fans(user_input.get(CONF_FANS) or ""), power)

    def _listen(self) -> None:
        """Keep the code the receiver gets last, until _stop_listening."""
        self._stop_listening()
        assert self._receiver is not None
        self._last_code = None

        @callback
        def signal(value: InfraredReceivedSignal) -> None:
            durations = received_settings(value.timings)
            if durations is not None:
                self._last_code = durations

        self._unsubscribe_codes = async_subscribe_receiver(self.hass, self._receiver, signal)

    def _stop_listening(self) -> None:
        if self._unsubscribe_codes is not None:
            self._unsubscribe_codes()
            self._unsubscribe_codes = None

    def _start_settings(self, states: list[dict[str, str]]) -> None:
        """Record these states in turn."""
        self._plan, self._plan_index, self._warned = states, 0, False
        self._listen()

    async def async_step_record_setting(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the remote set to the next state; the code received last
        when Next is selected is the state's."""
        assert self._settings is not None
        state = self._plan[self._plan_index]
        errors: dict[str, str] = {}
        if user_input is not None:
            code, self._last_code = self._last_code, None
            first = self._settings.states[0][1] if self._settings.states else None
            off = state.get("power") == "OFF" or state.get("mode") == "OFF"
            if code is None:
                errors["base"] = "no_setting_code"
            elif first is not None and not off and abs(len(code) - len(first)) > 2 and not self._warned:
                # Received in part, or a remote whose codes differ in length
                self._warned = True
                self._last_code = code
                errors["base"] = "other_length"
            else:
                self._settings.put(state, code)
                self._plan_index += 1
                self._warned = False
                if self._plan_index >= len(self._plan):
                    self._stop_listening()
                    return await self._async_finish_settings()
                state = self._plan[self._plan_index]
        previous = self._plan[self._plan_index - 1] if self._plan_index else {}
        changed = [name for name in (*SETTINGS, *state) if state.get(name) != previous.get(name)]
        return self.async_show_form(
            step_id="record_setting",
            data_schema=vol.Schema({}),
            errors=errors,
            description_placeholders={
                "number": str(self._plan_index + 1),
                "total": str(len(self._plan)),
                "state": describe(state),
                "changed": ", ".join(dict.fromkeys(changed)) if previous else "all",
                "received": str(len(self._settings.states[0][1])) if self._settings.states else "-",
            },
        )
