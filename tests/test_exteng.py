import pytest

from Core.Data import Production_Chain
from Core.errors import ConfigError, InvalidInput, UnknownOption
from Core.Logic.ExtEng import ExtEng
from Core.Logic.Nodes import NodeLimits
from Core.Logic.Optimizer import Optimizer
from Core.Logic.ProdEng import ProdEng

CONFIG = {"df_raw": [("copper_ore", 3200)], "min_yield": 0.5, "ext_tier": 4.5, "ext_bec_tier": "Tier 3"}


def engine(**changes):
    return ExtEng({**CONFIG, **changes})


def split(option):
    return option.buildings, option.beacons


@pytest.mark.parametrize("tier, best, near", [
    ("Tier 1", (16, 0), (16, 0)), ("Tier 2", (14, 2), (16, 0)), ("Tier 3", (11, 5), (13, 3)),
])
def test_projected_options(tier, best, near):
    options = engine(ext_bec_tier=tier).Projected("copper_ore")
    assert {name: split(o) for name, o in options.items()} == {
        "Most output": best, "Near best": near, "Least power": (16, 0)}


def test_curve_rises_to_one_peak_and_falls():
    outputs = [option.output for option in engine().Curve("copper_ore")]
    peak = outputs.index(max(outputs))
    assert peak == 5 and len(outputs) == 16
    assert outputs[:peak + 1] == sorted(outputs[:peak + 1])
    assert outputs[peak:] == sorted(outputs[peak:], reverse=True)


def test_power_of_miners_and_beacons():
    assert engine().Setup("copper_ore", 11, 5).energy == pytest.approx(11 * 1.8 + 5 * 48)
    assert engine().Setup("quartz", 11, 5, "Productivity").energy == 11 * 8 + 5 * 48


def test_only_raw_yield_is_drained():
    above = engine(yields={"copper_ore": 1.0})
    assert above.Setup("copper_ore", 10, 5).mined == pytest.approx(10 * 1.8)
    assert above.Setup("copper_ore", 10, 5, "Productivity").mined == pytest.approx(10)
    assert engine().Setup("copper_ore", 10, 5).mined == 0  # already at min yield
    assert engine(yields={"oxygen": 1.0}).Setup("oxygen").mined == 0


def test_sim_runs_down_to_min_yield():
    eng = engine(yields={"copper_ore": 0.52})
    steps = eng.Sim("copper_ore", eng.Setup("copper_ore"), parcels=10)
    first = 50_000 / (16 * 0.52 * 10)
    second = first + 50_000 / (16 * 0.51 * 10)
    assert [s[1] for s in steps] == [0.52, 0.51, 0.5]
    assert [s[0] for s in steps] == [0, pytest.approx(first, abs=1), pytest.approx(second, abs=1)]
    assert [s[2] for s in steps] == [374.4, 367.2, 360]
    assert len(engine().Sim("copper_ore", engine().Setup("copper_ore"))) == 1


def test_bad_input_says_why():
    with pytest.raises(ConfigError, match="ext_bec_tier"):
        ExtEng({k: v for k, v in CONFIG.items() if k != "ext_bec_tier"})
    with pytest.raises(UnknownOption, match="Unknown resource 'gears'"):
        engine().Setup("gears")
    with pytest.raises(UnknownOption, match="copper_ore"):
        engine(yields={"coper_ore": 1})
    with pytest.raises(InvalidInput, match="don't fit in 16 slots"):
        engine().Setup("coal", 14, 5)
    with pytest.raises(InvalidInput, match="whole number"):
        engine().Setup("coal", 2.5)


def test_connections():
    assert [engine().Connections(s) for s in (4, 5, 10, 11, 16)] == [3, 2, 2, 1, 1]
    assert engine(connection_Tech=False).Connections(2) == 1


def test_parcels_needed():
    assert engine().extractors_needed() == {
        "copper_ore": {"Most output": 72, "Near best": 74, "Least power": 89}}


def test_whole_white_science_chain_on_real_numbers():
    limits = NodeLimits(32, 40)
    producer = ProdEng({"df_prod": [], "prod_bec_qty": 0, "prod_bec_tier": "Tier 3", "limits": limits})
    plan = Optimizer(Production_Chain(), engine().Setups, producer.Setups, limits).plan("white_science", 250)
    assert plan.is_valid()
    assert all(step.spare >= -1e-3 for step in plan.steps.values())
