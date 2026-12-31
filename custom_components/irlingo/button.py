"""Buttons: one for each key of a remote, and for each button of an air
conditioner's remote that toggles, e.g. its light."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import IrlingoConfigEntry
from .device import toggle_features
from .entity import IrlingoEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: IrlingoConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add a button for each value of the remote's key feature, and for each
    feature that toggles."""
    remote = entry.runtime_data.remote
    keys = remote.features.get("key", {})
    async_add_entities(
        [
            *(IrlingoButton(entry, key) for key in keys),
            *(IrlingoToggleButton(entry, name) for name in toggle_features(remote)),
        ]
    )


class IrlingoButton(IrlingoEntity, ButtonEntity):
    """Sends one key of the remote."""

    def __init__(self, entry: IrlingoConfigEntry, key: str) -> None:
        """The button for a key, e.g. KEY_POWER."""
        super().__init__(entry, f"key_{key}")
        self._key = key
        self._attr_name = key

    async def async_press(self) -> None:
        """Send the key."""
        await self.device.async_send(self, {"key": self._key})


class IrlingoToggleButton(IrlingoEntity, ButtonEntity):
    """Presses a button of an air conditioner's remote that toggles, e.g. its
    light: the code of the climate entity's settings with the button pressed,
    or of the remote's template when it has no climate entity."""

    def __init__(self, entry: IrlingoConfigEntry, feature: str) -> None:
        """The button for a feature, e.g. light."""
        super().__init__(entry, f"toggle_{feature}")
        self._feature = feature
        self._value = next(v for v in entry.runtime_data.remote.features[feature] if v.upper() == "TOGGLE")
        self._attr_name = feature.replace("_", " ").capitalize()

    async def async_press(self) -> None:
        """Send the settings with the button pressed."""
        settings = self.device.settings() if self.device.settings else {}
        await self.device.async_send(self, {**settings, self._feature: self._value})
