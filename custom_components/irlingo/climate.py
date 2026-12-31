"""The climate entity of an air conditioner remote.

Every change sends one code with the features of the mode, the target
temperature (the remote's nearest value), the fan speed and the swing (the
remote's swing, vertical or updown feature, and its horizontal or leftright
one), as the ESPHome
component does for all but the swing. The remote's fan value AUTO becomes Home Assistant's "auto";
its other values are offered by name. The state is assumed: the mode,
temperature and fan speed of the last code sent, through this entity or with
remote.send_command, as far as the code holds them (an override of the remote
can send another fan speed than the one asked for), restored after a restart
without sending it. A remote with "temperatureunit": "F" has its
temperatures in Fahrenheit.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ATTR_FAN_MODE,
    ATTR_HVAC_MODE,
    ATTR_SWING_HORIZONTAL_MODE,
    ATTR_SWING_MODE,
    FAN_AUTO,
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util.unit_conversion import TemperatureConverter

from . import IrlingoConfigEntry
from .device import ClimateMapping, climate_mapping
from .entity import IrlingoEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: IrlingoConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the climate entity of an air conditioner remote."""
    if (mapping := climate_mapping(entry.runtime_data.remote)) is not None:
        async_add_entities([IrlingoClimate(entry, mapping)])


def _fan_mode(value: str) -> str:
    return FAN_AUTO if value.upper() == "AUTO" else value


# Swing values Home Assistant has names for in every language
SWING_NAMES = ("OFF", "ON", "BOTH", "VERTICAL", "HORIZONTAL")


def _swing_mode(value: str) -> str:
    return value.lower() if value.upper() in SWING_NAMES else value


class IrlingoClimate(IrlingoEntity, ClimateEntity, RestoreEntity):
    """An air conditioner controlled by its infrared remote."""

    _attr_name = None
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _enable_turn_on_off_backwards_compatibility = False

    def __init__(self, entry: IrlingoConfigEntry, mapping: ClimateMapping) -> None:
        """The climate entity of entry."""
        super().__init__(entry)
        self.mapping = mapping
        if mapping.fahrenheit:
            self._attr_temperature_unit = UnitOfTemperature.FAHRENHEIT
        self._attr_hvac_modes = [HVACMode(mode) for mode in mapping.modes]
        features = ClimateEntityFeature(0)
        if HVACMode.OFF in self._attr_hvac_modes and len(self._attr_hvac_modes) > 1:
            features |= ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF
        if mapping.temperatures:
            features |= ClimateEntityFeature.TARGET_TEMPERATURE
            self._attr_min_temp = mapping.temperatures[0][0]
            self._attr_max_temp = mapping.temperatures[-1][0]
            whole = all(number == int(number) for number, _ in mapping.temperatures)
            self._attr_target_temperature_step = 1.0 if whole else 0.5
            self._attr_target_temperature = self._nearest(70.0 if mapping.fahrenheit else 21.0)[0]
        self._fan_values = {_fan_mode(value): value for value in mapping.fan_values}
        if self._fan_values:
            features |= ClimateEntityFeature.FAN_MODE
            self._attr_fan_modes = list(self._fan_values)
            self._attr_fan_mode = FAN_AUTO if FAN_AUTO in self._fan_values else self._attr_fan_modes[0]
        self._swing_values = {_swing_mode(value): value for value in mapping.swing_values}
        if self._swing_values:
            features |= ClimateEntityFeature.SWING_MODE
            self._attr_swing_modes = list(self._swing_values)
            self._attr_swing_mode = _swing_mode(mapping.swing_default) if mapping.swing_default else None
        self._swing_horizontal_values = {_swing_mode(value): value for value in mapping.swing_horizontal_values}
        if self._swing_horizontal_values:
            features |= ClimateEntityFeature.SWING_HORIZONTAL_MODE
            self._attr_swing_horizontal_modes = list(self._swing_horizontal_values)
            default = mapping.swing_horizontal_default
            self._attr_swing_horizontal_mode = _swing_mode(default) if default else None
        self._attr_supported_features = features
        self._attr_hvac_mode = HVACMode.OFF if HVACMode.OFF in self._attr_hvac_modes else self._attr_hvac_modes[0]
        self._last_on_mode = next((m for m in self._attr_hvac_modes if m != HVACMode.OFF), None)

    def _nearest(self, temperature: float) -> tuple[float, str]:
        """The remote's temperature value nearest to temperature."""
        return min(self.mapping.temperatures, key=lambda entry: abs(entry[0] - temperature))

    def _towards(self, temperature: float) -> float:
        """The remote's temperature for a target asked for: the nearest one, but
        in a gap between its values (e.g. 11 to 15 °C for a remote with 10 and
        16 °C) the next one in the direction from the current target, so a
        thermostat card's arrows step over the temperatures it does not have."""
        number = self._nearest(temperature)[0]
        current = self._attr_target_temperature
        if abs(number - temperature) <= self._attr_target_temperature_step / 2 or current is None:
            return number
        numbers = [entry[0] for entry in self.mapping.temperatures]
        if temperature > current:
            return min((n for n in numbers if n >= temperature), default=numbers[-1])
        if temperature < current:
            return max((n for n in numbers if n <= temperature), default=numbers[0])
        return number

    async def async_added_to_hass(self) -> None:
        """Restore the last state without sending it: a restart must not switch
        the air conditioner."""
        await super().async_added_to_hass()
        self.async_on_remove(self.device.add_listener(self._async_code_sent))
        # The remote's buttons (light, turbo, ...) send these settings along
        self.device.settings = self._features
        self.async_on_remove(self._async_forget_settings)
        if (state := await self.async_get_last_state()) is None:
            return
        if state.state in self._attr_hvac_modes:
            self._attr_hvac_mode = HVACMode(state.state)
            if self._attr_hvac_mode != HVACMode.OFF:
                self._last_on_mode = self._attr_hvac_mode
        if self.mapping.temperatures and (temperature := state.attributes.get(ATTR_TEMPERATURE)) is not None:
            # The state has it in the system's unit, e.g. °C for a remote in °F
            temperature = TemperatureConverter.convert(
                float(temperature), self.hass.config.units.temperature_unit, self.temperature_unit
            )
            self._attr_target_temperature = self._nearest(temperature)[0]
        if state.attributes.get(ATTR_FAN_MODE) in self._fan_values:
            self._attr_fan_mode = state.attributes[ATTR_FAN_MODE]
        if state.attributes.get(ATTR_SWING_MODE) in self._swing_values:
            self._attr_swing_mode = state.attributes[ATTR_SWING_MODE]
        if state.attributes.get(ATTR_SWING_HORIZONTAL_MODE) in self._swing_horizontal_values:
            self._attr_swing_horizontal_mode = state.attributes[ATTR_SWING_HORIZONTAL_MODE]

    @callback
    def _async_forget_settings(self) -> None:
        if self.device.settings == self._features:
            self.device.settings = None

    async def _async_send_state(self) -> None:
        """Send the code for the current mode, temperature and fan speed."""
        await self.device.async_send(self, self._features())

    def _features(self) -> dict[str, str]:
        """The feature values of the current mode, temperature, fan speed and swing."""
        features = dict(self.mapping.modes[self._attr_hvac_mode])
        if self.mapping.temperature is not None and self._attr_target_temperature is not None:
            number, value = self._nearest(self._attr_target_temperature)
            self._attr_target_temperature = number
            features[self.mapping.temperature] = value
        if self.mapping.fan is not None and self._attr_fan_mode in self._fan_values:
            features[self.mapping.fan] = self._fan_values[self._attr_fan_mode]
        # A swing never chosen nor known is left to the remote's template
        if self.mapping.swing is not None and self._attr_swing_mode in self._swing_values:
            features[self.mapping.swing] = self._swing_values[self._attr_swing_mode]
        if (
            self.mapping.swing_horizontal is not None
            and self._attr_swing_horizontal_mode in self._swing_horizontal_values
        ):
            features[self.mapping.swing_horizontal] = self._swing_horizontal_values[self._attr_swing_horizontal_mode]
        return features

    @callback
    def _async_code_sent(self, requested: dict[str, str], code: str) -> None:
        """Show the mode, temperature and fan speed of a code sent: the values
        whose codes it holds, else the requested ones, else the current ones.
        A code pressing a button (TOGGLE), e.g. Coolix's swing, which may be the
        button's code alone, leaves them as they are."""
        if any(value.upper() == "TOGGLE" for value in requested.values()):
            return
        remote = self.device.remote

        def values(name: str | None) -> list[str]:
            if name is None:
                return []
            if found := remote.values_in(code, requested, name):
                return found
            return [requested[name]] if name in requested else []

        modes = [self._attr_hvac_mode, *(mode for mode in self.mapping.modes if mode != self._attr_hvac_mode)]
        for mode in modes:
            wanted = self.mapping.modes.get(mode)
            if wanted and all(value in values(name) for name, value in wanted.items()):
                self._attr_hvac_mode = HVACMode(mode)
                if mode != HVACMode.OFF:
                    self._last_on_mode = HVACMode(mode)
                break
        temperatures = values(self.mapping.temperature)
        numbers = [number for number, value in self.mapping.temperatures if value in temperatures]
        if numbers and self._attr_target_temperature not in numbers:
            self._attr_target_temperature = numbers[0]
        fans = values(self.mapping.fan)
        fan_modes = [fan_mode for fan_mode, value in self._fan_values.items() if value in fans]
        if fan_modes and self._attr_fan_mode not in fan_modes:
            self._attr_fan_mode = fan_modes[0]
        # The swing is only ever the one chosen here: a code sent otherwise,
        # e.g. Panasonic's frost mode, may set the vanes its own way, which
        # would then be sent with every later code
        if (swing := requested.get(self.mapping.swing or "")) is not None:
            self._attr_swing_mode = next(
                (m for m, v in self._swing_values.items() if v == swing), self._attr_swing_mode
            )
        horizontal = requested.get(self.mapping.swing_horizontal or "")
        if horizontal is not None:
            self._attr_swing_horizontal_mode = next(
                (m for m, v in self._swing_horizontal_values.items() if v == horizontal),
                self._attr_swing_horizontal_mode,
            )
        self.async_write_ha_state()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Switch to a mode."""
        self._attr_hvac_mode = hvac_mode
        if hvac_mode != HVACMode.OFF:
            self._last_on_mode = hvac_mode
        await self._async_send_state()

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set the target temperature, and the mode when given."""
        if (mode := kwargs.get(ATTR_HVAC_MODE)) is not None:
            self._attr_hvac_mode = HVACMode(mode)
            if self._attr_hvac_mode != HVACMode.OFF:
                self._last_on_mode = self._attr_hvac_mode
        if (temperature := kwargs.get(ATTR_TEMPERATURE)) is not None and self.mapping.temperatures:
            self._attr_target_temperature = self._towards(float(temperature))
        await self._async_send_state()

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        """Set the fan speed."""
        self._attr_fan_mode = fan_mode
        await self._async_send_state()

    async def async_set_swing_mode(self, swing_mode: str) -> None:
        """Set the swing (the vertical vanes)."""
        self._attr_swing_mode = swing_mode
        await self._async_send_state()

    async def async_set_swing_horizontal_mode(self, swing_horizontal_mode: str) -> None:
        """Set the horizontal swing."""
        self._attr_swing_horizontal_mode = swing_horizontal_mode
        await self._async_send_state()

    async def async_turn_on(self) -> None:
        """Switch on in the last mode used."""
        if self._last_on_mode is not None:
            await self.async_set_hvac_mode(self._last_on_mode)

    async def async_turn_off(self) -> None:
        """Switch off."""
        await self.async_set_hvac_mode(HVACMode.OFF)
