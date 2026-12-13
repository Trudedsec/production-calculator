from collections import Counter, defaultdict

import pytest

from Core.Logic.Layout import End, Layout
from Core.Logic.Optimizer import Optimizer
from Core.Logic.Selector import Selector

SWITCHES = {
    "empire": Selector(),
    "empire without upgrades": Selector(tiers={"edge_throughput": 0, "node_output": 0, "beacon": 1}),
    "infinite": Selector("infinite"),
    "infinite without patch cables": Selector("infinite", off=["patch_cable"]),
}
OPTIMIZERS = {name: Optimizer(switch) for name, switch in SWITCHES.items()}


def layout(name, product, rate):
    return Layout(OPTIMIZERS[name].plan(product, rate), SWITCHES[name])


@pytest.mark.parametrize("name", SWITCHES)
@pytest.mark.parametrize("product, rate", [
    ("bricks", 5), ("gears", 1500), ("drone", 200), ("yellow_science", 37), ("rocket_parts", 5),
])
def test_every_link_follows_the_rules(name, product, rate):
    factory = layout(name, product, rate)
    assert factory.problems() == []

    links = Counter()
    arrives = defaultdict(set)
    for wire in factory.wires:
        links[wire.source] += 1
        links[wire.target] += 1
        arrives[wire.target].add(wire.item)
        if name.startswith("infinite") and (wire.source in factory.supply or wire.target == "warehouse"):
            assert wire.source in factory.nodes or wire.target in factory.nodes
    assert all(links[node] <= 25 for node in factory.nodes)
    assert len({(wire.source, wire.target) for wire in factory.wires}) == len(factory.wires)
    for parcel, option in factory.parcels.items():
        assert links[parcel] <= option.max_connections
        assert arrives[parcel] == set(option.inputs)
    assert arrives[factory.exit] == {product}


def test_one_maker_and_one_user_need_no_node():
    factory = layout("empire", "gears", 20)
    assert [(wire.source, wire.target) for wire in factory.wires if wire.item == "iron_plates"] == [("iron_plates 1", "gears 1")]
    assert factory.nodes == {}  # raw materials and the product go straight from and to the hub


def star(makers, takers):
    factory = layout("empire", "gears", 20)
    ends = [End(f"maker {i}", links, 1) for i, links in enumerate(makers)], [End(f"user {i}", links, 1) for i, links in enumerate(takers)]
    return factory._star(*ends)


@pytest.mark.parametrize("makers, takers, front, back", [
    ([1] * 10, [1] * 15, 0, 0),   # 25 links fit on one node
    ([1] * 10, [1] * 16, 1, 0),
    ([1] * 30, [1] * 30, 1, 1),   # 23 places in the middle, 24 on the others
    ([2] * 10, [1] * 5, 1, 0),    # every maker has one link to the middle, one to the other node
    ([2] * 30, [1] * 5, 3, 0),    # too many for that, so none of them links to the middle
])
def test_nodes_go_around_a_middle_one(makers, takers, front, back):
    found = star(makers, takers)
    assert (found.front, found.back) == (front, back)
    used = Counter(("in", place) if place else "middle" for _, places in found.makers for place in places)
    used += Counter(("out", place) if place else "middle" for _, places in found.takers for place in places)
    assert used.pop("middle", 0) <= 25 - front - back
    assert all(count <= 24 for count in used.values())
    assert all(len(set(places)) == end.links for end, places in [*found.makers, *found.takers])


def test_every_maker_gets_an_equal_share():
    found = star([2] * 60, [1] * 20)
    count = Counter(place for _, places in found.makers for place in places)
    assert 0 not in count and max(count.values()) - min(count.values()) <= 1


def test_whoever_needs_it_most_is_closest():
    factory = layout("empire", "gears", 20)
    takers = [End("calm", 1, 5)] * 30 + [End("tight", 1, 60)] * 10
    found = factory._star([End(f"maker {i}", 1, 10) for i in range(20)], takers)
    assert all(0 in places for end, places in found.takers if end.parcel == "tight")


def test_big_factories_split_into_more_networks():
    factory = layout("infinite without patch cables", "satellite", 1500)
    into = [wire.source for wire in factory.wires if wire.target == "warehouse"]
    assert len(into) > 1 and len(set(into)) == len(into)
    assert factory.problems() == []


def test_items_a_warehouse_refuses_get_a_note():
    assert "doesn't take rocket_parts" in layout("infinite", "rocket_parts", 1).notes[0]
    assert layout("infinite", "drone", 1).notes == []
