"""The air conditioner remotes derived from ESPHome's IR climate platforms: the
climate entity gets the modes, temperatures and fan speeds of each. That they
send what ESPHome sends was checked when deriving them with
tools/esphome_climate_ir."""

from pathlib import Path

import pytest

from custom_components.irlingo.device import climate_mapping
from custom_components.irlingo.remotes import load_remote, remote_types


@pytest.mark.parametrize(
    ("name", "modes", "temperatures", "fans"),
    [
        (
            "midea/hvac_midea_coolix",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (17, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "delonghi/hvac_delonghi",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (13, 32),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        ("remko/hvac_remko_ar715", {"cool", "dry", "fan_only", "off"}, (16, 30), ["AUTO", "LOW", "MEDIUM", "HIGH"]),
        (
            "ballu/hvac_ballu_ykr",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 32),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "daikin/hvac_daikin_esphome",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (10, 30),
            ["AUTO", "QUIET", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "daikin/hvac_daikin_brc",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (15.6, 32.1),
            ["LOW", "MEDIUM", "HIGH"],
        ),
        (
            "emmeti/hvac_emmeti",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "fujitsu/hvac_fujitsu_arrew4e",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "QUIET", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "gree/hvac_gree_esphome",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "gree/hvac_gree_yan_esphome",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "gree/hvac_gree_yaa_esphome",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "gree/hvac_gree_yac_esphome",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "gree/hvac_gree_yac1fb9",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "gree/hvac_gree_yb1fa",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "gree/hvac_gree_yx1ff",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "QUIET", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "gree/hvac_gree_yag",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "gree/hvac_gree_yaw1f",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "gree/hvac_gree_yaa1fb8",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "hitachi/hvac_hitachi_ac424",
            {"cool", "dry", "fan_only", "heat", "off"},
            (16, 32),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        ("islandaire/hvac_islandaire", {"cool", "fan_only", "heat", "off"}, (16.1, 31.1), ["AUTO", "LOW", "HIGH"]),
        (
            "mistral/hvac_mistral",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "noblex/hvac_noblex",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "panasonic/hvac_panasonic_dke_esphome",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH", "MINIMUM", "MAXIMUM"],
        ),
        (
            "panasonic/hvac_panasonic_jke_esphome",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH", "MINIMUM", "MAXIMUM"],
        ),
        (
            "panasonic/hvac_panasonic_lke_esphome",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH", "MINIMUM", "MAXIMUM"],
        ),
        (
            "panasonic/hvac_panasonic_nke_esphome",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH", "MINIMUM", "MAXIMUM"],
        ),
        (
            "panasonic/hvac_panasonic_ckp_esphome",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH", "MINIMUM", "MAXIMUM"],
        ),
        (
            "panasonic/hvac_panasonic_rkr",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 30),
            ["AUTO", "LOW", "MEDIUM", "HIGH", "MINIMUM", "MAXIMUM"],
        ),
        (
            "pioneer/hvac_pd_pioneer",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 31),
            ["AUTO", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "toshiba/hvac_toshiba_esphome",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (17, 30),
            ["AUTO", "QUIET", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "toshiba/hvac_toshiba_ras_2819t",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (18, 30),
            ["AUTO", "QUIET", "LOW", "MEDIUM", "HIGH"],
        ),
        (
            "toshiba/hvac_toshiba_seiya",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (17, 30),
            ["AUTO", "QUIET", "LOW", "MEDIUM", "HIGH"],
        ),
        ("whynter/hvac_whynter", {"cool", "dry", "fan_only", "heat", "off"}, (16, 32), ["LOW", "MEDIUM", "HIGH"]),
        (
            "mitsubishi/hvac_mitsubishi_esphome",
            {"cool", "dry", "fan_only", "heat", "heat_cool", "off"},
            (16, 31),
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
    assert list(mapping.fan_values) == fans


def test_air_conditioners_listed() -> None:
    """Every air conditioner remote is offered when adding an air conditioner:
    it has the climate type."""
    remotes = Path(__file__).resolve().parents[2] / "conf" / "remotes"
    names = sorted(f"{path.parent.name}/{path.stem}" for path in remotes.glob("*/hvac_*.json"))
    listed = {name for name, types in remote_types().items() if "climate" in types}
    assert [name for name in names if name not in listed] == []
