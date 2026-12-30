"""The air conditioner remotes derived from infrared-protocols: the climate
entity gets the modes and temperatures of each. That they send what the library
sends is checked by tools/infrared_protocols/derive.py, in its own CI step with
the library version they come from."""

import pytest

from custom_components.irlingo.device import climate_mapping
from custom_components.irlingo.encoder import Remote
from custom_components.irlingo.remotes import load_remote


@pytest.mark.parametrize(
    ("name", "modes", "temperatures", "step"),
    [
        ("lg/hvac_lg", {"cool", "dry", "fan_only", "heat", "off"}, (16, 30), 1),
        ("haier/hvac_haier_tundra", {"heat_cool", "cool", "dry", "heat", "fan_only", "off"}, (16, 30), 1),
        ("tcl/hvac_tcl112", {"heat", "dry", "cool", "fan_only", "heat_cool", "off"}, (16, 31), 0.5),
        # The power button toggles, so the entity has no off: power=TOGGLE or OFF with remote.send_command
        ("whirlpool/hvac_whirlpool_dg11j1_3a", {"heat", "heat_cool", "cool", "dry", "fan_only"}, (18, 32), 1),
        ("whirlpool/hvac_whirlpool_dg11j1_91", {"heat", "heat_cool", "cool", "dry", "fan_only"}, (16, 30), 1),
    ],
)
def test_climate_mapping(name: str, modes: set[str], temperatures: tuple[float, float], step: float) -> None:
    """The climate entity's modes and temperature range of each derived remote."""
    mapping = climate_mapping(load_remote(name))
    assert mapping is not None
    assert set(mapping.modes) == modes
    numbers = [number for number, _ in mapping.temperatures]
    assert (numbers[0], numbers[-1]) == temperatures
    assert numbers[1] - numbers[0] == step
    assert mapping.fan_values[0] == "AUTO"


def test_climate_mapping_heat_cool_and_auto() -> None:
    """A remote with both AUTO and HEAT_COOL modes (e.g. one converted from
    SmartIR) has both Home Assistant modes, heat_cool and auto; with AUTO
    alone, AUTO is heat_cool as before."""
    remote = load_remote("daikin/hvac_daikin")
    assert climate_mapping(remote).modes["heat_cool"]["mode"] == "AUTO"
    data = dict(remote.data)
    data["features"] = {**remote.data["features"], "mode": {**remote.data["features"]["mode"]}}
    data["features"]["mode"]["HEAT_COOL"] = data["features"]["mode"]["AUTO"]
    mapping = climate_mapping(Remote(data, "both"))
    assert mapping.modes["heat_cool"]["mode"] == "HEAT_COOL"
    assert mapping.modes["auto"]["mode"] == "AUTO"
