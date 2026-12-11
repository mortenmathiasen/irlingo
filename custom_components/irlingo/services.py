"""The irlingo.dashboard_card action: a dashboard card for a remote."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.util.yaml import dump
import voluptuous as vol

from .card import climate_card, keys_card
from .const import DOMAIN
from .device import IrlingoDevice, climate_mapping

ATTR_CONFIG_ENTRY_ID = "config_entry_id"
SERVICE_DASHBOARD_CARD = "dashboard_card"

SCHEMA = vol.Schema({vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string})


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions."""

    async def dashboard_card(call: ServiceCall) -> ServiceResponse:
        entry = hass.config_entries.async_get_entry(call.data[ATTR_CONFIG_ENTRY_ID])
        if entry is None or entry.domain != DOMAIN:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_remote")
        if entry.state is not ConfigEntryState.LOADED:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="remote_not_loaded")
        card = remote_card(hass, entry.entry_id, entry.title, entry.runtime_data)
        return {"card": card, "yaml": dump(card)}

    hass.services.async_register(
        DOMAIN, SERVICE_DASHBOARD_CARD, dashboard_card, schema=SCHEMA, supports_response=SupportsResponse.ONLY
    )


def remote_card(hass: HomeAssistant, entry_id: str, title: str, device: IrlingoDevice) -> dict:
    """The card of a remote, with the ids its entities have now."""
    entries = [e for e in er.async_entries_for_config_entry(er.async_get(hass), entry_id) if not e.disabled]
    climate = next((e.entity_id for e in entries if e.domain == "climate"), None)
    mapping = climate_mapping(device.remote)
    if climate is not None and mapping is not None:
        return climate_card(title, climate, list(mapping.modes), bool(mapping.fan_values))
    prefix = f"{entry_id}_key_"
    entities = {e.unique_id.removeprefix(prefix): e.entity_id for e in entries if e.unique_id.startswith(prefix)}
    keys = list(device.remote.features.get("key", {}))
    if entities:
        types = device.remote.data.get("types")
        return keys_card(title, keys, entities, types if isinstance(types, list) else [])
    remote = next((e.entity_id for e in entries if e.domain == "remote"), None)
    return {"type": "entities", "title": title, "entities": [remote] if remote else []}
