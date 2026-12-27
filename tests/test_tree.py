import json
import re
import tempfile
from pathlib import Path

import pytest

from Core.Data import (
    EMPIRE, EXTENDER, GAME_FOLDERS, GAME_ICONS, INFINITE, OWN_POWER, BeaconInfo, Production_Chain, building_names,
    find_icon, game_id, icon_file, maker_name, shown_name,
)
from Core.errors import InvalidInput
from Core.Gui.TreeView import TreeView
from Core.Logic.Factory import MOST_OUTPUT, Factory
from Core.Logic.Optimizer import GOALS
from Core.Logic.Selector import Selector
from Core.Logic.Tree import MADE, ON_THE_SIDE, OUT, RAW, FactoryTree

CASES = [
    (EMPIRE, "coal", "drone", 200), (EMPIRE, "coal", "yellow_science", 200), (INFINITE, "coal", "white_science", 200),
    (INFINITE, "solar", "satellite", 1), (INFINITE, OWN_POWER, "gen5_chip", 10),
]


@pytest.fixture(scope="module", params=CASES, ids=lambda case: f"{case[2]}-{case[1]}")
def tree(request):
    mode, power, product, rate = request.param
    return FactoryTree(Factory(Selector(mode, power=power)).Build(product, rate))


@pytest.fixture(scope="module")
def drones():
    return Factory(Selector()).Projected()


def test_all_of_an_item_is_accounted_for(tree):
    for branch in tree.branches.values():
        assert sum(branch.goes_to.values()) + branch.spare == pytest.approx(branch.needed), branch.item


def test_the_places_in_the_tree_add_up_to_the_whole_item(tree):
    places = tree.Walk()
    assert {twig.item for twig in places} == set(tree.branches)
    for branch in tree.branches.values():
        here = [twig for twig in places if twig.item == branch.item]
        total = sum(twig.amount for twig in here)
        assert total <= branch.needed - branch.spare + 1e-6, branch.item
        if not any(other.spare > 1e-9 for other in tree.branches.values()):
            assert total == pytest.approx(branch.needed), branch.item
        assert sum(twig.share for twig in here) <= 1 + 1e-9


def test_it_says_the_same_as_the_plan(tree):
    plan = tree.plan
    assert sum(branch.energy for branch in tree.branches.values()) == pytest.approx(plan.energy)
    for item, option in plan.supply.items():
        branch = tree.branches[item]
        assert (branch.kind, branch.needed) == (RAW, option.needed)
        assert branch.used.count * branch.used.gives == pytest.approx(option.rate)
    for item, step in plan.steps.items():
        branch = tree.branches[item]
        assert (branch.kind, branch.used.count) == (MADE, step.parcels)
        assert branch.needed == pytest.approx(step.needed + sum(branch.on_the_side.values()))


def test_ash_comes_on_the_side_from_the_power():
    tree = FactoryTree(Factory(Selector()).Build("yellow_science", 50))
    ash = tree.branches["coal_ash"]
    assert ash.kind == ON_THE_SIDE and ash.used is None
    assert ash.on_the_side == {"power": pytest.approx(ash.needed)}


def test_the_tree_can_stop_early(drones):
    tree = FactoryTree(drones["Fewest parcels"])
    assert [twig.item for twig in tree.Walk(0)] == ["drone", "power"]
    assert max(twig.level for twig in tree.Walk(1)) == 1
    assert tree.branches["drone"].goes_to == {OUT: 200}


def test_the_page_holds_every_plan_and_needs_nothing_else(drones):
    view = TreeView(drones)
    page = view.Page()
    data = json.loads(re.search(r"const DATA = (.*);\n", page).group(1))
    assert [plan["goal"] for plan in data["plans"]] == list(drones)
    assert data == json.loads(json.dumps(view.Data()))
    assert not re.search(r"""(src|href)=["']?http""", page)
    with tempfile.TemporaryDirectory() as folder:
        assert view.Save(Path(folder) / "new" / "tree.html").read_text(encoding="utf-8") == page
    with pytest.raises(InvalidInput):
        TreeView({})


def test_names_are_the_games_own():
    assert shown_name("aluminum") == "Aluminium"
    assert shown_name("gen1_chip") == "Gen1 Chip"
    assert icon_file("satellite") == "satelite-96.png"
    assert find_icon("gears", [Path("nowhere")]) is None


@pytest.mark.skipif(not any(folder.is_dir() for folder in GAME_ICONS), reason="the game isn't installed")
@pytest.mark.parametrize("mode", [EMPIRE, INFINITE])
def test_every_item_has_a_picture(mode):
    assert [item for item in [*Production_Chain(mode).production_chain, "power"] if not find_icon(item)] == []


def test_the_network_holds_every_link_and_says_what_each_end_is(drones):
    for blueprint, plan in zip(drones.values(), TreeView(drones).Data()["plans"]):
        layout = blueprint.layout
        assert sum(len(links) for links in plan["wires"].values()) == len(layout.wires)
        assert {name for links in plan["wires"].values() for link in links for name in link[:2]} == set(plan["places"])
        into_exit = sum(flow for source, target, flow, _ in plan["wires"][blueprint.plan.product] if target == layout.exit)
        assert into_exit == pytest.approx(blueprint.run.output, rel=0.01)
        assert all(limit is None or flow <= limit + 1e-6 for links in plan["wires"].values() for _, _, flow, limit in links)
        assert set(plan["trouble"]) <= set(plan["places"])
        assert {name for name, (kind, _) in plan["places"].items() if kind == "node"} == set(layout.nodes)
        assert all(item in plan["items"] for _, item in plan["places"].values())
        assert plan["estimate"] == blueprint.plan.estimate >= blueprint.plan.rate


def test_the_network_says_what_is_inside_each_parcel(drones):
    for blueprint, plan in zip(drones.values(), TreeView(drones).Data()["plans"]):
        layout = blueprint.layout
        assert set(plan["inside"]) == set(layout.parcels) | set(layout.power)
        for name, option in layout.parcels.items():
            inside = plan["inside"][name]
            counts = [count for _, count in inside["parts"]]
            assert counts[0] == option.buildings and sum(counts) == option.buildings + option.beacons + option.extenders
            assert inside["slots"][0] <= inside["slots"][1] and inside["parcel"] == option.parcel


@pytest.mark.skipif(not any((folder / "index.html").is_file() for folder in GAME_FOLDERS), reason="the game isn't installed")
def test_the_page_says_what_limits_a_plan_and_which_plans_are_the_same(drones):
    data = TreeView(drones).Data()
    for blueprint, plan in zip(drones.values(), data["plans"]):
        room = blueprint.plan.room
        assert plan["limited_by"] == min(room, key=room.get)
        assert blueprint.plan.rate * room[plan["limited_by"]] == pytest.approx(plan["estimate"])
        assert plan["twins"] == [goal for goal, other in drones.items() if other.layout is blueprint.layout]
    assert data["headroom"] == 0.05 and data["slots"] == {"production": 32}


MOST_CASES = {
    "tier 1 without foundry": (INFINITE, "coal", {"beacon": 1, "patch_cable": 0, "energy_efficiency": 5}, ("foundry",), "gears", 1024),
    "every research": (INFINITE, "solar", {}, (), "drone", 200),
    "empire": (EMPIRE, "coal", {}, (), "drone", 200),
    "many parcels": (EMPIRE, "coal", {}, (), "yellow_science", 200),
    "byproduct": (INFINITE, "coal", {}, (), "petroleum_barrel", 100),
}


@pytest.fixture(scope="module", params=MOST_CASES.values(), ids=MOST_CASES)
def most(request):
    mode, power, tiers, off, product, rate = request.param
    factory = Factory(Selector(mode, power=power, tiers=tiers, off=off))
    base = factory.Build(product, rate, GOALS["Fewest parcels"])
    return base, factory.Most(base)


def test_most_output_makes_more_from_the_same_raw_materials(most):
    base, best = most
    assert best.works and best.run.output >= best.plan.rate * 0.995 and best.plan.rate <= best.limit
    assert best.plan.rate >= best.limit * 0.85 and best.plan.parcels <= Factory.MOST_PARCELS
    assert sum(option.beacons for option in best.layout.parcels.values()) > 0
    for item, taken in best.plan.feed.items():
        assert taken <= base.plan.feed.get(item, 0.0) + 1e-3, item


# CALC_MATH: 1 smelter turns 2 ore into 1 plate; 31 Tier 1 beacons add 2% each, so 1024 ore can't give more than 512 x 1.62.
def test_most_output_comes_close_to_the_limit_worked_out_by_hand():
    factory = Factory(Selector(INFINITE, tiers={"beacon": 1, "patch_cable": 0}, off=("foundry",)))
    base = factory.Build("iron_plates", 512, GOALS["Fewest parcels"])
    best = factory.Most(base)
    assert base.plan.feed["iron_ore"] == pytest.approx(1024)
    assert best.limit == pytest.approx(512 * 1.62) and best.plan.rate >= best.limit * 0.98


def test_most_output_is_the_same_plan_when_nothing_beats_it():
    factory = Factory(Selector(INFINITE, off=("speed_beacon", "productivity_beacon")))
    base = factory.Build("gears", 1024, GOALS["Fewest parcels"])
    assert factory.Most(base) is base
    page = TreeView({"Fewest parcels": base, MOST_OUTPUT: base}).Data()
    assert page["plans"][1]["twins"] == ["Fewest parcels", MOST_OUTPUT] and page["beacons"]["why"] == "switched off"


def test_the_page_says_why_there_are_no_beacons():
    factory = Factory(Selector(INFINITE, research=["Assembly Parcel"]))
    page = TreeView({"Fewest parcels": factory.Build("gears", 10)}).Data()
    assert page["beacons"] == {"tier": 0, "bonus": {}, "why": "needs Beacon Tech"} and page["plans"][0]["beacons"] == 0


def test_a_setups_power_counts_energy_efficiency_like_the_rest_of_the_page(tree):
    for item, step in tree.plan.steps.items():
        full = tree.branches[item].used.energy * step.parcels
        assert full == pytest.approx(step.parcels * step.option.energy * tree.switch.energy_multiplier)
        assert tree.branches[item].energy <= full + 1e-6


def test_buildings_go_by_the_games_own_names():
    assert (maker_name("gears"), maker_name("aluminum"), maker_name("drone")) == ("Gear Press", "Aluminium Smelter", "Drone Factory")
    names = building_names()[0]
    assert names[EXTENDER] == "Connection Extender" and names[BeaconInfo.building("Speed", "Tier 2")] == "Speed Beacon T2"
    assert "testBuilding" not in names
    for mode in (EMPIRE, INFINITE):
        assert all(game_id(item) in building_names()[1] for item in Production_Chain(mode).production_chain)


def test_a_building_without_the_game_gets_a_plain_name(monkeypatch):
    monkeypatch.setattr("Core.Data.game.building_names", lambda: ({}, {}))
    assert maker_name("gears") == "Gears maker"
