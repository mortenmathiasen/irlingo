"""The air conditioner remotes derived from infrared-protocols, the library behind
Home Assistant's infrared integrations, in the version Home Assistant pins: every
combination of feature values sends what the library sends, and the climate
entity gets the modes and temperatures of each."""

import importlib.util
import itertools
import json
from pathlib import Path

import pytest

from custom_components.irlingo.device import climate_mapping
from custom_components.irlingo.remotes import load_remote

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("derive", ROOT / "tools/infrared_protocols/derive.py")
derive = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(derive)


@pytest.mark.parametrize("path", list(derive.REMOTES))
def test_remote_sends_what_the_library_sends(path: str) -> None:
    """The remote is what derive.py writes, and every code the library accepts is identical, timings included."""
    data = json.loads((ROOT / "conf/remotes" / path).read_text(encoding="utf-8"))
    tests = data.pop("tests")
    assert data == derive.REMOTES[path], "conf/remotes differs from tools/infrared_protocols/derive.py"
    assert len(tests) > 20

    remote = load_remote(path.removesuffix(".json"))
    names = list(data["features"])
    compared = 0
    for values in itertools.product(*(data["features"][name] for name in names)):
        features = dict(zip(names, values, strict=True))
        try:
            expected = derive.library_timings(path, features)
        except ValueError:  # a combination the library refuses, e.g. Haier QUIET in DRY
            continue
        assert remote.timings(remote.encode(features)) == expected, features
        compared += 1
    assert compared >= 840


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
