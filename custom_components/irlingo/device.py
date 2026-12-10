"""A configured irlingo remote: encoding and sending its codes."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from homeassistant.components.infrared import InfraredCommand, InfraredEmitterConsumerEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

from .const import DEFAULT_FREQUENCY, DOMAIN, MODE_GUESSES
from .encoder import EncodeError, Remote


class IrlingoCommand(InfraredCommand):
    """A code irlingo encoded, as raw timings for any infrared emitter."""

    def __init__(self, timings: list[int], modulation: int) -> None:
        """Pulses positive, spaces negative, in microseconds; modulation in Hz."""
        super().__init__(modulation=modulation)
        self._timings = timings

    def get_raw_timings(self) -> list[int]:
        """The timings of the code."""
        return list(self._timings)


# Feature names of the louvres, in the order looked for
SWING_FEATURES = ("vertical", "updown")
SWING_HORIZONTAL_FEATURES = ("horizontal", "leftright")


@dataclass
class ClimateMapping:
    """How a remote's features become a climate entity."""

    # Home Assistant HVAC mode: the features sent for it
    modes: dict[str, dict[str, str]]
    temperature: str | None = None
    # (degrees, the feature value), sorted
    temperatures: list[tuple[float, str]] = field(default_factory=list)
    fan: str | None = None
    fan_values: list[str] = field(default_factory=list)
    # The louvres: up/down is Home Assistant's swing mode, left/right its
    # horizontal swing mode
    swing: str | None = None
    swing_values: list[str] = field(default_factory=list)
    swing_horizontal: str | None = None
    swing_horizontal_values: list[str] = field(default_factory=list)


def _number(value: str) -> float | None:
    try:
        return float(value)
    except ValueError:
        return None


def climate_mapping(remote: Remote) -> ClimateMapping | None:
    """The climate entity of an air conditioner remote, guessed from its feature
    names (mode, power, temperature, fan) as the ESPHome component does; None
    when the remote has no mode feature with values like HEAT or COOL."""
    features = remote.features
    modes: dict[str, dict[str, str]] = {}
    for value in features.get("mode", {}):
        mode = MODE_GUESSES.get(value.upper())
        if mode and mode not in modes:
            modes[mode] = {"mode": value}
    power = features.get("power", {})
    if modes and "ON" in power and "OFF" in power:
        for values in modes.values():
            values["power"] = "ON"
        modes["off"] = {"power": "OFF"}
    if not modes:
        return None

    mapping = ClimateMapping(modes)
    if "temperature" in features:
        temperatures = sorted(
            (number, value) for value in features["temperature"] if (number := _number(value)) is not None
        )
        if temperatures:
            mapping.temperature = "temperature"
            mapping.temperatures = temperatures
    if "fan" in features:
        mapping.fan = "fan"
        mapping.fan_values = list(features["fan"])
    if swing := next((name for name in SWING_FEATURES if name in features), None):
        mapping.swing = swing
        mapping.swing_values = list(features[swing])
    if swing := next((name for name in SWING_HORIZONTAL_FEATURES if name in features), None):
        mapping.swing_horizontal = swing
        mapping.swing_horizontal_values = list(features[swing])
    return mapping


class IrlingoDevice:
    """A remote sent through an infrared emitter. Remotes with a toggle bit send
    another code every other press; which one is next survives restarts."""

    def __init__(self, hass: HomeAssistant, entry_id: str, remote: Remote, emitter: str) -> None:
        """Use a loaded remote and the emitter entity to send it through."""
        self.hass = hass
        self.remote = remote
        self.emitter = emitter
        self.toggled = False
        # Called with the feature values and the code of every code sent
        self._listeners: list[Callable[[dict[str, str], str], None]] = []
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.{entry_id}")

    async def async_load(self) -> None:
        """Restore the toggle state."""
        if self.remote.has_toggle and (data := await self._store.async_load()):
            self.toggled = bool(data.get("toggled", False))

    def command(self, features: dict[str, str]) -> IrlingoCommand:
        """The command for these feature values."""
        return self._encode(features)[1]

    def _encode(self, features: dict[str, str]) -> tuple[str, IrlingoCommand]:
        """The code for these feature values, and its command."""
        for name, value in features.items():
            if not self.remote.has_feature(name, value):
                raise HomeAssistantError(f"Remote {self.remote.name} has no feature {name}={value}")
        try:
            code = self.remote.encode(features, self.toggled)
            timings = self.remote.timings(code)
        except EncodeError as err:
            raise HomeAssistantError(f"Remote {self.remote.name}: {err}") from err
        return code, IrlingoCommand(timings, self.remote.frequency or DEFAULT_FREQUENCY)

    def add_listener(self, listener: Callable[[dict[str, str], str], None]) -> Callable[[], None]:
        """Call listener with the feature values and the code of every code sent,
        through any entity of the remote; returns the function removing it."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    async def async_send(self, entity: InfraredEmitterConsumerEntity, features: dict[str, str]) -> None:
        """Send the code for these feature values through the entity's emitter."""
        code, command = self._encode(features)
        await entity._send_command(command)  # noqa: SLF001
        for listener in list(self._listeners):
            listener(features, code)
        if self.remote.has_toggle:
            self.toggled = not self.toggled
            self._store.async_delay_save(lambda: {"toggled": self.toggled}, 1)
