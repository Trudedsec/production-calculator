from collections import Counter

import pytest

from Core.Data import (
    BEACON_COST, EMPIRE, INFINITE, NODE, OWN_POWER, PARCELS, POWER_SOURCES, Production_Chain,
    ingredients_of,
)
from Core.Logic.BuildCost import BEACON, GENERATOR, MAKER, NODES, PARCEL, SUPPLY, BuildCost
from Core.Logic.Factory import Factory
from Core.Logic.Selector import Selector

CASES = [
    (EMPIRE, "coal", "gears", 50), (EMPIRE, "coal", "drone", 200),
    (INFINITE, "coal", "gen2_chip", 20), (INFINITE, "solar", "satellite", 1), (INFINITE, OWN_POWER, "gen5_chip", 10),
]


@pytest.fixture(scope="module", params=CASES, ids=lambda case: f"{case[0]}-{case[2]}")
def built(request):
    mode, power, product, rate = request.param
    return BuildCost(Factory(Selector(mode, power=power)).Build(product, rate))


def counted(cost, kind):
    return sum(bill.count for bill in cost.bills if bill.kind == kind)


@pytest.mark.parametrize("mode", [EMPIRE, INFINITE])
def test_every_made_item_has_a_build_cost(mode):
    for item, recipe in Production_Chain(mode).production_chain.items():
        assert recipe.get("Build"), item
        assert "Build" not in ingredients_of(recipe), item


def test_gear_press_matches_the_game():
    assert Production_Chain(EMPIRE).production_chain["gears"]["Build"] == {"iron_plates": 5, "bricks": 15}


def test_beacon_tiers_match_the_game():
    assert BEACON_COST["Tier 3"] == {"steel": 1000, "gen4_chip": 1000}


def test_makers_match_the_layout(built):
    layout = built.blueprint.layout
    assert counted(built, MAKER) == sum(option.buildings for option in layout.parcels.values())
    assert counted(built, BEACON) == sum(option.beacons for option in layout.parcels.values())


def test_parcels_and_nodes_match_the_layout(built):
    layout = built.blueprint.layout
    assert counted(built, PARCEL) == len(layout.parcels) + len(layout.power)
    assert counted(built, NODES) == (len(layout.nodes) if NODE.cost else 0)


def test_generators_match_the_power_plan(built):
    power, mode = built.blueprint.plan.power, built.switch.mode.name
    expected = power.parcels * power.buildings if power.source in POWER_SOURCES[mode] else 0
    assert counted(built, GENERATOR) == expected


def test_supply_upgrades_are_paid_once(built):
    for item, used in built.blueprint.plan.supply.items():
        bill = next((bill for bill in built.bills if bill.kind == SUPPLY and bill.what == item), None)
        if used.cost:
            assert bill.total == pytest.approx(dict(used.cost))


def test_total_is_every_bill_added_up(built):
    summed = Counter()
    for bill in built.bills:
        summed.update({item: qty * bill.count for item, qty in bill.each.items()})
    assert built.total == pytest.approx(dict(summed))
    assert all(qty > 0 for qty in built.total.values())


def test_parcel_costs_come_from_the_parcel_list(built):
    types = PARCELS[built.switch.mode.name]
    for bill in built.bills:
        if bill.kind == PARCEL:
            assert dict(bill.each) == types[bill.what.removesuffix(" parcel")].cost
