import pytest

from Core.errors import ConfigError, InvalidInput, NoUsableOption, UnknownOption
from Core.Logic.ProdEng import ProdEng
from Core.Logic.Selector import Selector

ENGINES = {mode: ProdEng({"switch": Selector(mode), "df_prod": [("gears", 250)]}) for mode in ("empire", "infinite")}
EVERYTHING = [
    (mode, item) for mode, engine in ENGINES.items()
    for item in engine.producer.chain.production_chain if item not in engine.producer.switch.supply
]


@pytest.fixture
def engine():
    return ENGINES["empire"]


@pytest.mark.parametrize("mode, item", EVERYTHING)
def test_every_option_works_and_the_sim_agrees(mode, item):
    engine = ENGINES[mode]
    if mode == "empire" and item == "satellite":
        with pytest.raises(NoUsableOption, match="300 copper_plates"):
            engine.Setups(item)
        return
    options = engine.Projected(item)
    assert len(options) == 3
    best = options["Most output"].output
    for option in options.values():
        assert option.output >= best / 2
        assert option.fits
        # Given exactly what the plan says it needs, it makes what the plan says
        run = engine.Sim(option, option.inputs)
        assert run.output == pytest.approx(option.output, rel=0.01, abs=0.01)


def test_only_the_fullest_parcels_are_kept(engine):
    setups = engine.Setups("gears")
    kinds = [(o.beacons, o.beacon_type, o.connections) for o in setups]
    assert len(kinds) == len(set(kinds))
    assert (32, 0) in [(o.buildings, o.beacons) for o in setups]


def test_trim_leaves_out_makers_you_don_t_need(engine):
    full = engine.producer.Setup("gears", 32, 0)
    assert engine.Trim(full, 30).buildings == 15
    assert engine.Trim(full, 31).output == 32
    assert engine.Trim(full, 64) is full


@pytest.mark.parametrize("kind", ["Speed", "Productivity"])
def test_short_input_cuts_output_by_the_same_share(engine, kind):
    option = engine.producer.Setup("gen1_chip", 10, 10, kind)
    run = engine.Sim(option, {"silicon": option.inputs["silicon"] / 4})
    assert run.uptime == pytest.approx(0.25, rel=0.01)
    assert run.held_back_by == "silicon"
    assert run.inputs["copper_cables"] == pytest.approx(option.inputs["copper_cables"] / 4, rel=0.02)


def test_big_recipes_wait_for_a_full_batch(engine):
    run = engine.Sim(engine.producer.Setup("white_science", 1, 0), {"rocket_parts": 10})
    # 100 parts arrive in 10 ticks, the pad fires in the next one
    assert run.first_output == 11
    assert run.held_back_by == "rocket_parts"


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
    option = engine.producer.Setup("gears", 32, 0)
    assert engine.Sim(option, power=0.5).inputs["iron_plates"] == 16
    assert engine.Sim(option, power=0.5, quirks=True).inputs["iron_plates"] == 8


def test_nothing_arrives_nothing_is_made(engine):
    run = engine.Sim(engine.producer.Setup("gears", 5, 0), {"iron_plates": 0})
    assert (run.output, run.first_output, run.held_back_by) == (0, None, "iron_plates")


def test_bad_input_says_why(engine):
    option = engine.producer.Setup("gears", 5, 0)
    with pytest.raises(ConfigError, match="Producer is missing settings: switch"):
        ProdEng({})
    with pytest.raises(UnknownOption, match="Did you mean 'iron_plates'"):
        engine.Sim(option, {"iron_plate": 5})
    with pytest.raises(InvalidInput, match="share from 0 to 1"):
        engine.Sim(option, power=50)


def test_parcels_needed(engine):
    needed = engine.producers_needed()["gears"]
    assert needed["Most output"] == min(needed.values()) and set(needed) == {"Most output", "Least power", "Least input"}
