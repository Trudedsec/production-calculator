import pytest

from Core.Data import Production_Chain
from Core.errors import InvalidInput, NoUsableOption
from Core.Logic.Nodes import NodeLimits
from Core.Logic.Production import Producer

CHAIN = Production_Chain()
MAX_TECH = NodeLimits(edge_throughput=32, node_multiplier=40)
CONFIG = {"df_prod": [("gears", 250)], "prod_bec_qty": 0, "prod_bec_tier": "Tier 3", "limits": MAX_TECH}


def producer(**changes):
    return Producer({**CONFIG, **changes})


@pytest.mark.parametrize("item, expected", [
    ("gears", (2, 32)), ("gen1_chip", (3, 32)), ("gen2_chip", (4, 26)),
    ("gen3_chip", (5, 20)), ("gen4_chip", (6, 14)), ("gen5_chip", (7, 8)),
])
def test_inputs_decide_links_and_links_decide_slots(item, expected):
    assert producer().Con_Req(CHAIN.get_recipe(item)) == expected


def test_every_slot_count_has_connections():
    assert [producer().Connections(s) for s in (2, 3, 8, 9, 14, 15, 20, 21, 26, 27, 32)] == [
        8, 7, 7, 6, 6, 5, 5, 4, 4, 3, 3]
    with pytest.raises(InvalidInput, match="32 slots"):
        producer().Connections(33)


def test_without_connection_tech():
    early = producer(connection_Tech=False)
    assert early.Con_Req(CHAIN.get_recipe("gears")) == (2, 32)
    with pytest.raises(NoUsableOption, match="needs 4 links"):
        early.Con_Req(CHAIN.get_recipe("gen2_chip"))


def test_speed_raises_inputs_and_productivity_does_not():
    speed = producer().Setup("gears", 10, 5, "Speed")
    lean = producer().Setup("gears", 10, 5, "Productivity")
    assert (speed.output, speed.inputs["iron_plates"], speed.energy) == (36, 18, 10 * 2 * 1.8 + 5 * 48)
    assert (lean.output, lean.inputs["iron_plates"], lean.energy) == (28, 10, 10 * 2 + 5 * 48)


def test_defaults_use_your_beacons_and_fill_the_rest():
    option = producer(prod_bec_qty=6).Setup("gears")
    assert (option.buildings, option.beacons) == (26, 6)


def test_blocked_output_slows_the_makers():
    pads = producer().Setup("white_science", 4, 0)
    assert pads.output == 1250
    assert pads.inputs["rocket_parts"] == pytest.approx(400 * 1250 / 1600)


def test_setups_that_do_not_fit_say_why():
    with pytest.raises(InvalidInput, match="1500 copper_plates, but a parcel holds 1250"):
        producer().Setup("satellite", 5, 0)
    with pytest.raises(InvalidInput, match="need 7 links, but 9 used slots allow 6"):
        producer().Setup("gen5_chip", 9, 0)
    with pytest.raises(InvalidInput, match="whole number"):
        producer().Setup("gears", 2.5, 0)
    with pytest.raises(InvalidInput, match="mined, not made"):
        producer().Setup("coal")
    with pytest.raises(InvalidInput, match="links"):
        producer(limits=NodeLimits(8, 2)).Setup("iron_plates", 32, 0)
