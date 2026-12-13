"""Recording an air conditioner's remote: the settings to record, in order.

An air conditioner's remote sends all its settings with every press, so its
codes are recorded by state, not by key. tools/ir2irlingo.py derives a
feature for each setting from codes that differ from the first by one
setting's value; a few codes changing two settings show where one setting
forces another (e.g. a fan mode sending a fixed temperature). The plan
starts from a base state and changes one setting at a time, in the order a
remote's buttons reach them: the modes, the temperatures up and down, the
fan speeds; then those cross-checks, and off last.
"""

from __future__ import annotations

from collections.abc import Sequence

# Modes as the climate entity knows them (const.MODE_GUESSES)
MODES = ("HEAT", "COOL", "AUTO", "DRY", "FAN")
# Fan speeds suggested for a remote
FANS = "AUTO, LOW, MEDIUM, HIGH"
# The base temperature, when the range has it
BASE_TEMPERATURE = 22.0


def temperatures(minimum: float, maximum: float, step: float) -> list[str]:
    """The temperatures from minimum to maximum, as the remote shows them:
    22 or 22.5."""
    if step <= 0 or maximum < minimum:
        return []
    values, value = [], minimum
    while value <= maximum + 1e-9:
        values.append(_temperature(value))
        value += step
    return values


def _temperature(value: float) -> str:
    rounded = round(value * 2) / 2
    return str(int(rounded)) if rounded == int(rounded) else str(rounded)


def fans(text: str) -> list[str]:
    """Fan speeds typed as a list: AUTO, LOW, MEDIUM, HIGH."""
    names: list[str] = []
    for part in text.replace(";", ",").split(","):
        name = "_".join(part.strip().upper().split())
        if name and name not in names:
            names.append(name)
    return names


def base_state(modes: Sequence[str], temps: Sequence[str], fan_speeds: Sequence[str], power: bool) -> dict[str, str]:
    """The state every other state differs from: heating if the remote heats,
    22 °C or the middle of the range, the first fan speed."""
    state: dict[str, str] = {}
    if power:
        state["power"] = "ON"
    state["mode"] = "HEAT" if "HEAT" in modes else modes[0]
    if temps:
        numbers = [float(t) for t in temps]
        middle = min(numbers, key=lambda t: (abs(t - BASE_TEMPERATURE), t))
        state["temperature"] = _temperature(middle)
    if fan_speeds:
        state["fan"] = fan_speeds[0]
    return state


def plan(modes: Sequence[str], temps: Sequence[str], fan_speeds: Sequence[str], power: bool) -> list[dict[str, str]]:
    """The states to record, in order. modes are of MODES; a remote with
    an on/off button gets a power setting, off as the last state; one
    without has OFF among its modes, recorded last too."""
    on_modes = [m for m in modes if m != "OFF"]
    if not on_modes:
        return []
    off_mode = "OFF" in modes and not power
    base = base_state(on_modes, temps, fan_speeds, power)
    states = [base]

    def add(**changes: str) -> None:
        state = base | changes
        if state not in states:
            states.append(state)

    for mode in on_modes:
        add(mode=mode)
    if temps:
        index = list(temps).index(base["temperature"])
        for temp in [*temps[index + 1 :], *reversed(temps[:index])]:
            add(temperature=temp)
    for fan in fan_speeds:
        add(fan=fan)
    # Cross-checks: each other mode at another temperature and fan speed
    other_temp = next((t for t in reversed(temps) if t != base.get("temperature")), None) if temps else None
    other_fan = next((f for f in reversed(fan_speeds) if f != base.get("fan")), None) if fan_speeds else None
    for mode in on_modes:
        if mode == base["mode"]:
            continue
        if other_temp is not None:
            add(mode=mode, temperature=other_temp)
        if other_fan is not None:
            add(mode=mode, fan=other_fan)
    if power:
        add(power="OFF")
    elif off_mode:
        add(mode="OFF")
    return states
