"""A dashboard card for a remote, laid out from its keys and types.

An air conditioner gets a thermostat card with its modes and fan speeds. A
remote with keys gets buttons laid out as on a remote: power, volume and
channel, the arrows around OK, the numbers, the play keys and the colour keys,
in an order depending on its types (a player's play keys come first), and the
keys that fit none of these in a list.
"""

from __future__ import annotations

import re
from typing import Any

# A slot of the layout: the key names that fill it (after normalize()), its label and icon
Slot = tuple[tuple[str, ...], str, str]

POWER: list[Slot] = [
    (("POWER", "ONOFF", "IO", "POWERTOGGLE", "STANDBY", "OPERATE"), "Power", "mdi:power"),
    (("ON", "POWERON", "ALLON"), "On", "mdi:power-on"),
    (("OFF", "POWEROFF", "ALLOFF"), "Off", "mdi:power-off"),
    (("MUTE", "MUTING"), "Mute", "mdi:volume-mute"),
    (("INPUT", "SOURCE", "TVVIDEO", "TVAV", "AV", "INPUTSELECT"), "Input", "mdi:import"),
]
VOLUME: list[Slot] = [
    (("VOLUMEDOWN", "VOLDOWN", "VOL-", "VOLUME-"), "Volume -", "mdi:volume-minus"),
    (("VOLUMEUP", "VOLUP", "VOL+", "VOLUME+"), "Volume +", "mdi:volume-plus"),
    (("CHANNELDOWN", "CHDOWN", "CH-", "CHANNEL-", "P-", "PROG-", "PROGRAMDOWN"), "Channel -", "mdi:minus-box"),
    (("CHANNELUP", "CHUP", "CH+", "CHANNEL+", "P+", "PROG+", "PROGRAMUP"), "Channel +", "mdi:plus-box"),
    (("-", "MINUS", "DOWN-"), "-", "mdi:minus"),
    (("+", "PLUS", "UP+"), "+", "mdi:plus"),
]
NAVIGATION: list[Slot] = [
    (("MENU", "SETUP"), "Menu", "mdi:menu"),
    (("UP", "CURSORUP"), "Up", "mdi:chevron-up"),
    (("BACK", "EXIT", "RETURN"), "Back", "mdi:arrow-u-left-top"),
    (("LEFT", "CURSORLEFT"), "Left", "mdi:chevron-left"),
    (("OK", "ENTER", "SELECT"), "OK", "mdi:checkbox-blank-circle-outline"),
    (("RIGHT", "CURSORRIGHT"), "Right", "mdi:chevron-right"),
    (("HOME",), "Home", "mdi:home"),
    (("DOWN", "CURSORDOWN"), "Down", "mdi:chevron-down"),
    (("INFO", "DISPLAY", "EPG", "GUIDE"), "Info", "mdi:information-outline"),
]
NUMBERS: list[Slot] = [((str(n), f"NUM{n}", f"DIGIT{n}"), str(n), f"mdi:numeric-{n}") for n in (*range(1, 10), 0)]
TRANSPORT: list[Slot] = [
    (("PREVIOUS", "PREVIOUSSONG", "PREV", "SKIPBACK", "SKIPREV"), "Previous", "mdi:skip-previous"),
    (("REWIND", "REW", "FASTREVERSE"), "Rewind", "mdi:rewind"),
    (("PLAY", "PLAYCD"), "Play", "mdi:play"),
    (("PLAYPAUSE",), "Play/pause", "mdi:play-pause"),
    (("PAUSE", "PAUSECD"), "Pause", "mdi:pause"),
    (("STOP", "STOPCD"), "Stop", "mdi:stop"),
    (("FASTFORWARD", "FF", "FWD", "FORWARD"), "Forward", "mdi:fast-forward"),
    (("NEXT", "NEXTSONG", "SKIPFWD", "SKIPNEXT"), "Next", "mdi:skip-next"),
    (("RECORD", "REC"), "Record", "mdi:record"),
    (("EJECT", "EJECTCD", "EJECTCLOSECD", "OPEN", "OPENCLOSE"), "Eject", "mdi:eject"),
]
COLOURS: list[Slot] = [
    (("RED",), "Red", "mdi:square-rounded"),
    (("GREEN",), "Green", "mdi:square-rounded"),
    (("YELLOW",), "Yellow", "mdi:square-rounded"),
    (("BLUE",), "Blue", "mdi:square-rounded"),
]
COLOUR_OF = {"Red": "red", "Green": "green", "Yellow": "yellow", "Blue": "blue"}

# The sections of a type of device, in order
SECTIONS = {
    "player": ["power", "transport", "navigation", "numbers", "volume", "colours"],
    "audio": ["power", "volume", "transport", "numbers", "navigation", "colours"],
    "light": ["power", "volume", "numbers", "transport", "navigation", "colours"],
    "fan": ["power", "volume", "numbers", "transport", "navigation", "colours"],
}
DEFAULT_SECTIONS = ["power", "volume", "navigation", "numbers", "colours", "transport"]


def normalize(key: str) -> str:
    """A key name as the slots name it: KEY_VOLUMEUP, vol_up and Vol+ are VOLUMEUP, VOLUP and VOL+."""
    name = key.upper()
    for prefix in ("KEY_", "BTN_"):
        name = name.removeprefix(prefix)
    return re.sub(r"[^A-Z0-9+-]", "", name)


def _button(entity_id: str, name: str, icon: str) -> dict[str, Any]:
    card: dict[str, Any] = {
        "type": "button",
        "entity": entity_id,
        "name": name,
        "icon": icon,
        "show_state": False,
        "tap_action": {
            "action": "perform-action",
            "perform_action": "button.press",
            "target": {"entity_id": entity_id},
        },
    }
    if name in COLOUR_OF:
        card["icon_color"] = COLOUR_OF[name]
    return card


_BLANK: dict[str, Any] = {"type": "button", "name": " ", "show_icon": False, "tap_action": {"action": "none"}}


def _grid(cards: list[dict[str, Any]], columns: int) -> dict[str, Any]:
    return {"type": "grid", "columns": columns, "square": False, "cards": cards}


class _Layout:
    """Places a remote's keys into the slots of the sections."""

    def __init__(self, keys: list[str], entities: dict[str, str]) -> None:
        self.entities = entities
        # The first key of each normalized name
        self.keys: dict[str, str] = {}
        for key in keys:
            self.keys.setdefault(normalize(key), key)
        self.used: set[str] = set()

    def fill(self, slots: list[Slot]) -> list[tuple[str, dict[str, Any]] | None]:
        """The key and button of each slot the remote has a key for, None for the others."""
        filled: list[tuple[str, dict[str, Any]] | None] = []
        for names, label, icon in slots:
            key = next((self.keys[n] for n in names if n in self.keys and self.keys[n] not in self.used), None)
            if key is None:
                filled.append(None)
            else:
                self.used.add(key)
                filled.append((key, _button(self.entities[key], label, icon)))
        return filled

    def give_back(self, cells: list[tuple[str, dict[str, Any]] | None]) -> None:
        """Leave the keys of a section that is not shown to the list of other keys."""
        for cell in cells:
            if cell is not None:
                self.used.discard(cell[0])

    def section(self, name: str) -> dict[str, Any] | None:
        """The grid of a section, None when the remote has too few of its keys."""
        if name == "navigation":
            cells = self.fill(NAVIGATION)
            if sum(cells[i] is not None for i in (1, 3, 5, 7)) < 2:  # no arrow pad
                self.give_back(cells)
                return None
            return _grid([cell[1] if cell else _BLANK for cell in cells], 3)
        if name == "numbers":
            cells = self.fill(NUMBERS)
            if any(cell is None for cell in cells):
                self.give_back(cells)
                return None
            buttons = [cell[1] for cell in cells if cell]
            for button in buttons:
                button["show_name"] = False  # the icon is the digit
            return _grid([*buttons[:9], _BLANK, buttons[9], _BLANK], 3)
        slots = {"power": POWER, "volume": VOLUME, "transport": TRANSPORT, "colours": COLOURS}[name]
        buttons = [cell[1] for cell in self.fill(slots) if cell]
        if not buttons:
            return None
        return _grid(buttons, min(len(buttons), 5 if name == "transport" else 4))


def keys_card(title: str, keys: list[str], entities: dict[str, str], types: list[str]) -> dict[str, Any]:
    """The card of a remote with keys: entities maps each key to its button entity."""
    keys = [key for key in keys if key in entities]
    layout = _Layout(keys, entities)
    order = next((SECTIONS[t] for t in types if t in SECTIONS), DEFAULT_SECTIONS)
    cards = [card for name in order if (card := layout.section(name)) is not None]
    rest = [entities[key] for key in keys if key not in layout.used]
    if rest:
        cards.append({"type": "entities", "title": "More keys", "entities": rest})
    return {"type": "vertical-stack", "title": title, "cards": cards}


def climate_card(title: str, climate: str, hvac_modes: list[str], has_fan: bool) -> dict[str, Any]:
    """The card of an air conditioner: a thermostat with its modes and fan speeds."""
    features: list[dict[str, Any]] = [{"type": "climate-hvac-modes", "hvac_modes": hvac_modes}]
    if has_fan:
        features.append({"type": "climate-fan-modes", "style": "dropdown"})
    return {"type": "thermostat", "entity": climate, "name": title, "features": features}
