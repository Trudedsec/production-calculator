import pytest

from Core.errors import InvalidInput, NoUsableOption
from Core.Logic.Production import Producer, fill_pace
from Core.Logic.Selector import Selector


def producer(mode="empire", prod_bec_qty=0, **how):
    return Producer({"switch": Selector(mode, **how), "prod_bec_qty": prod_bec_qty})


def split(option):
    return option.buildings, option.beacons, option.connections


@pytest.mark.parametrize("item, expected", [
    ("gears", (32, 0, 3)), ("gen1_chip", (32, 0, 3)), ("gen2_chip", (26, 0, 4)), ("gen5_chip", (8, 0, 7)),
])
def test_links_decide_how_many_makers_fit(item, expected):
    # Factory Empire: 3 links for a full parcel, 4 up to 26 slots ... 8 for only 2
    assert split(producer().Setup(item)) == expected


def test_without_connection_tech():
    early = producer(off=["connection_tech"])
    assert split(early.Setup("gears")) == (32, 0, 3)
    with pytest.raises(NoUsableOption, match="1 maker \\+ 0 beacons of 'gen2_chip' need 4 links"):
        early.Setup("gen2_chip")


def test_extenders_add_links_in_infinite():
    option = producer("infinite").Setup("gen2_chip", parcel="workshop")
    assert (option.buildings, option.extenders, option.max_connections) == (12, 1, 4)
    with pytest.raises(NoUsableOption, match="more than it can have"):
        producer("infinite", off=["connection_extender"]).Setup("gen2_chip", parcel="workshop")


def test_raw_materials_come_straight_from_a_hub():
    smelter = producer().Setup("iron_plates", 32, parcel="production")
    assert smelter.links == {"iron_plates": 1, "iron_ore": 1, "coal": 1}
    # Without upgrades 8 fit through a link out of a factory. Hubs have no such limit.
    early = producer(tiers={"edge_throughput": 0, "node_output": 0}).Setup("iron_plates", 20)
    assert early.links == {"iron_plates": 3, "iron_ore": 1, "coal": 1}


def test_the_product_goes_straight_into_the_hub():
    early = producer(tiers={"edge_throughput": 0, "node_output": 0})
    assert early.Setup("iron_plates", 20, last=True).links["iron_plates"] == 1


def test_speed_raises_inputs_and_productivity_does_not():
    speed = producer().Setup("gears", 10, 5, "Speed")
    lean = producer().Setup("gears", 10, 5, "Productivity")
    assert (speed.output, speed.inputs["iron_plates"], speed.energy) == (36, 18, 10 * 2 * 1.8 + 5 * 48)
    assert (lean.output, lean.inputs["iron_plates"], lean.energy) == (28, 10, 10 * 2 + 5 * 48)
    assert speed.idle == lean.idle == 5 * 48


def test_defaults_use_your_beacons_and_fill_the_rest():
    # One maker more needs another link out, and then fewer slots may be in use
    assert split(producer(prod_bec_qty=6).Setup("gears")) == (20, 6, 4)
    assert split(producer(prod_bec_qty=6).Setup("gears", beacon_type="Productivity")) == (21, 6, 3)


def test_full_storage_slows_the_makers():
    pads = producer().Setup("white_science", 1, 0, last=True)
    assert pads.output == 256  # one pad makes 400, the parcel holds 256
    assert pads.inputs["rocket_parts"] == pytest.approx(100 * 256 / 400)


def test_byproducts_only_count_when_they_are_linked():
    refinery = producer("infinite")
    assert refinery.Setup("petroleum_barrel", 10).byproducts == {}
    linked = refinery.Setup("petroleum_barrel", 10, byproducts=True)
    assert (linked.byproducts, linked.links["sulfur"]) == ({"sulfur": 10}, 1)


@pytest.mark.parametrize("needs, arrives, storage, pace", [
    ((10,), (10,), 256, 1),       # exactly enough
    ((10,), (4,), 256, 4 / 10),   # 4, 8, 12 ... two crafts every 5 ticks
    ((10,), (4,), 10, 1 / 3),     # 4, 8, 10: full, so 2 never arrive
    ((10, 1), (4, 9), 256, 4 / 10),
])
def test_makers_that_wait_for_their_inputs(needs, arrives, storage, pace):
    assert fill_pace(needs, arrives, 1, storage) == pytest.approx(pace)


def test_one_satellite_maker_waits_for_its_links():
    option = producer("infinite", off=["patch_cable"]).Setup("satellite", 1, parcel="assembly")
    assert option.output < 0.5 and option.connections <= option.max_connections


def test_setups_that_do_not_fit_say_why():
    with pytest.raises(NoUsableOption, match="1 maker of 'satellite' needs 300 copper_plates at once, but a production parcel holds 256"):
        producer().Setup("satellite")
    with pytest.raises(InvalidInput, match="need 7 links, and in a production parcel those leave room for 8"):
        producer().Setup("gen5_chip", 9, 0)
    with pytest.raises(InvalidInput, match="whole number"):
        producer().Setup("gears", 2.5, 0)
    with pytest.raises(InvalidInput, match="raw material, not made"):
        producer().Setup("coal")
    with pytest.raises(InvalidInput, match="leave no slots"):
        producer().Setup("gears", None, 32)
