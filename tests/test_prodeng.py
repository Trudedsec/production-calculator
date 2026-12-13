import pytest

from Core.Data import Production_Chain
from Core.Data.recipes import EXTRACTED_RESOURCES
from Core.errors import ConfigError, InvalidInput, UnknownOption
from Core.Logic.Nodes import NodeLimits
from Core.Logic.ProdEng import ProdEng

CRAFTED = [item for item in Production_Chain().production_chain if item not in EXTRACTED_RESOURCES]
MAX_TECH = NodeLimits(edge_throughput=32, node_multiplier=40)
CONFIG = {"df_prod": [("gears", 250)], "prod_bec_qty": 0, "prod_bec_tier": "Tier 3", "limits": MAX_TECH}


@pytest.fixture(scope="module")
def engine():
    return ProdEng(CONFIG)


@pytest.mark.parametrize("item", CRAFTED)
def test_every_option_works_and_the_sim_agrees(engine, item):
    options = engine.Projected(item)
    assert len(options) == 3
    best = options["Most output"].output
    for option in options.values():
        assert option.output >= best / 2
        assert option.connections(MAX_TECH) <= option.max_connections
        assert max([option.output, *option.inputs.values()]) <= 1250
        # Given exactly what the plan says it needs, it makes what the plan says
        run = engine.Sim(option, option.inputs)
        assert run.output == pytest.approx(option.output, rel=0.01)


@pytest.mark.parametrize("kind", ["Speed", "Productivity"])
def test_short_input_cuts_output_by_the_same_share(engine, kind):
    option = engine.producer.Setup("gen1_chip", 10, 10, kind)
    run = engine.Sim(option, {"silicon": option.inputs["silicon"] / 4})
    assert run.uptime == pytest.approx(0.25, rel=0.01)
    assert run.held_back_by == "silicon"
    assert run.inputs["copper_cables"] == pytest.approx(option.inputs["copper_cables"] / 4, rel=0.02)


def test_big_recipes_wait_for_a_full_batch(engine):
    run = engine.Sim(engine.producer.Setup("white_science", 1, 0), {"rocket_parts": 10})
    # 100 parts arrive in 10 ticks, the pad fires in the next one, then every 10
    assert run.first_output == 11
    assert [tick for tick, made in enumerate(run.history[:40], 1) if made] == [11, 21, 31]
    assert run.output == pytest.approx(40)


def test_output_that_is_not_taken_stops_the_makers(engine):
    option = engine.producer.Setup("gears", 32, 0)
    half = engine.Sim(option, take=32)
    assert (half.output, half.inputs["iron_plates"], half.held_back_by) == (32, 16, "output")
    assert engine.Sim(option, take=0).output == 0


def test_low_power(engine):
    option = engine.producer.Setup("gears", 32, 0)
    run = engine.Sim(option, power=0.5)
    assert (run.output, run.inputs["iron_plates"], run.held_back_by) == (32, 16, "power")
    # Smelters don't use power
    assert engine.Sim(engine.producer.Setup("iron_plates", 10, 0), power=0.5).output == 10


def test_quirks_are_off_unless_asked_for(engine):
    option = engine.producer.Setup("gears", 19, 13, "Speed")
    short = {"iron_plates": 10}
    assert engine.Sim(option, short).output == pytest.approx(20, rel=0.02)
    assert engine.Sim(option, short, quirks=True).output > 25
    low = engine.Sim(engine.producer.Setup("gears", 32, 0), power=0.5, quirks=True)
    assert (low.output, low.inputs["iron_plates"]) == (32, 8)


def test_full_supply_has_no_quirks(engine):
    option = engine.producer.Setup("gears", 19, 13, "Speed")
    assert engine.Sim(option, option.inputs).output == engine.Sim(option, option.inputs, quirks=True).output


def test_nothing_arrives_nothing_is_made(engine):
    run = engine.Sim(engine.producer.Setup("gears", 5, 0), {"iron_plates": 0})
    assert (run.output, run.first_output, run.held_back_by) == (0, None, "iron_plates")


def test_bad_input_says_why(engine):
    option = engine.producer.Setup("gears", 5, 0)
    with pytest.raises(ConfigError, match="Producer is missing"):
        ProdEng({})
    with pytest.raises(UnknownOption, match="Did you mean 'iron_plates'"):
        engine.Sim(option, {"iron_plate": 5})
    with pytest.raises(InvalidInput, match="share from 0 to 1"):
        engine.Sim(option, power=50)


def test_parcels_needed(engine):
    assert engine.producers_needed() == {"gears": {"Most output": 3, "Least power": 4, "Least input": 5}}
