"""The air conditioner remotes derived from ESPHome's IR climate platforms: the
climate entity gets the modes and temperatures of each. That they send what
ESPHome sends was checked when deriving them with tools/esphome_climate_ir, for
every combination of their features."""

import pytest

from custom_components.irlingo.device import climate_mapping
from custom_components.irlingo.remotes import load_remote


@pytest.mark.parametrize(
    ("name", "modes", "temperatures", "fans"),
    [
        (
            "midea/hvac_midea_coolix",
            {"heat_cool", "heat", "cool", "dry", "fan_only", "off"},
            (17, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "delonghi/hvac_delonghi",
            {"heat_cool", "heat", "cool", "dry", "fan_only", "off"},
            (13, 32),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "remko/hvac_remko_ar715",
            {"cool", "dry", "fan_only", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
    ],
)
def test_climate_mapping(name: str, modes: set[str], temperatures: tuple[float, float], fans: list[str]) -> None:
    """The climate entity's modes, temperature range and fan speeds of each remote."""
    mapping = climate_mapping(load_remote(name))
    assert mapping is not None
    assert set(mapping.modes) == modes
    numbers = [number for number, _ in mapping.temperatures]
    assert (numbers[0], numbers[-1]) == temperatures
    assert numbers[1] - numbers[0] == 1
    assert list(mapping.fan_values) == fans
