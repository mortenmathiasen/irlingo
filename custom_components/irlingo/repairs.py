"""Repairs: a recorded remote irlingo now has itself can be replaced by it."""

from __future__ import annotations

from typing import Any

from homeassistant import data_entry_flow
from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir

from .const import CONF_REMOTE, DOMAIN
from .remotes import delete_own_recording


class UseReleasedRemoteFlow(RepairsFlow):
    """Switch a recorded remote to irlingo's remote sending the same codes."""

    def __init__(self, data: dict[str, Any]) -> None:
        """The entry, irlingo's remote, and its key for each recorded one."""
        self._data = data

    async def async_step_init(self, user_input: dict[str, str] | None = None) -> data_entry_flow.FlowResult:
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input: dict[str, str] | None = None) -> data_entry_flow.FlowResult:
        """Switch, keeping the buttons' entity ids, and move the recorded
        files to irlingo/deleted."""
        entry = self.hass.config_entries.async_get_entry(self._data["entry_id"])
        if entry is None:
            return self.async_abort(reason="entry_gone")
        if user_input is None:
            return self.async_show_form(
                step_id="confirm",
                description_placeholders={"title": entry.title, "remote": self._data["remote"]},
            )
        registry = er.async_get(self.hass)
        for old, new in self._data["keys"].items():
            entity_id = registry.async_get_entity_id("button", DOMAIN, f"{entry.entry_id}_key_{old}")
            if entity_id is not None and old != new:
                registry.async_update_entity(entity_id, new_unique_id=f"{entry.entry_id}_key_{new}")
        recorded = entry.data[CONF_REMOTE]
        await self.hass.async_add_executor_job(delete_own_recording, recorded)
        self.hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_REMOTE: self._data["remote"]})
        self.hass.config_entries.async_schedule_reload(entry.entry_id)
        ir.async_delete_issue(self.hass, DOMAIN, f"released_{entry.entry_id}")
        return self.async_create_entry(data={})


async def async_create_fix_flow(hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None) -> RepairsFlow:
    """The fix of an issue."""
    assert data is not None
    return UseReleasedRemoteFlow(data)
