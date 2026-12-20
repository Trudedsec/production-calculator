import json

import pytest

from Core.Data import INFINITE, BeaconInfo, route
from Core.errors import InvalidInput
from Core.Gui import Bridge as bridge
from Core.Gui.AnalyzeView import AnalyzeView
from Core.Logic.Analyzer import CopySim, FactoryPlan
from Core.Logic.Selector import Selector

PLAN = {
    "mode": "infinite", "save": "Autosave",
    "parcels": [
        {"id": "p1", "name": "Workshop-3", "type": "workshop", "slots": 16, "links": 3, "storage": 256,
         "split": "equal-share", "buildings": [["ironSmelter", 6], ["gearPress", 8], ["connectionExtender", 1]]},
        {"id": "p2", "name": "Node-1", "type": "node", "slots": 0, "links": 25, "storage": 1250, "buildings": []},
        {"id": "p3", "name": "Workshop-4", "type": "workshop", "slots": 16, "links": 3, "storage": 256, "buildings": [["kiln", 4]]},
    ],
    "links": [
        {"source": "p1", "target": "p2", "item": "gears", "lanes": 2},
        {"source": "src", "target": "p1", "item": "ironOre"},
        {"source": "p1", "target": "w9", "item": "gears"},
    ],
    "outside": {"src": {"name": "Iron Ore Source", "type": "source"}, "w9": {"name": "Workshop-9", "type": "workshop"}},
}


# INFO: One parcel of 32 copper smelters fed by a node, like the players' own copies: ore from a Source, coal from a node outside.
SMELTERS = {
    "mode": "infinite",
    "parcels": [
        {"id": "n", "name": "Node-11", "type": "node", "links": 25, "storage": 1250, "buildings": []},
        {"id": "c", "name": "Copper Plates-9", "type": "assembly", "slots": 32, "links": 6, "storage": 384,
         "buildings": [["copperSmelter", 32]]},
    ],
    "links": [
        {"source": "src", "target": "n", "item": "copperOre"},
        {"source": "n", "target": "c", "item": "copperOre"},
        {"source": "coal", "target": "c", "item": "coal"},
        {"source": "c", "target": "out", "item": "copperPlates"},
    ],
    "outside": {"src": {"name": "Source-4", "type": "source"}, "coal": {"name": "Node-2", "type": "node"},
                "out": {"name": "Node-13", "type": "node"}},
}


def view(data, switch=None):
    return AnalyzeView(FactoryPlan(data), switch or Selector(INFINITE))


def with_link(data, lanes):
    links = [{**link, "lanes": lanes} if link["source"] == "n" else link for link in data["links"]]
    return {**data, "links": links}


def test_a_plan_keeps_build_order_and_counts_extenders_as_four_slots():
    plan = FactoryPlan(PLAN)
    parcel = plan.parcels["p1"]
    assert [building for building, _ in parcel.buildings] == ["ironSmelter", "gearPress", "connectionExtender"]
    assert parcel.used_slots == 6 + 8 + 4


def test_links_go_by_the_calculators_item_names_and_those_to_outside_say_what_is_there():
    plan = FactoryPlan(PLAN)
    assert [(link.source, link.target, link.item, link.lanes) for link in plan.links] == [("p1", "p2", "gears", 2)]
    assert plan.Ports("p1") == ({}, {"gears": 1}) and plan.Ports("p2") == ({"gears": 1}, {})
    into, out_of = plan.Outside("p1")
    assert [(item, end.name, end.kind) for item, end in into] == [("iron_ore", "Iron Ore Source", "source")]
    assert [(item, end.name) for item, end in out_of] == [("gears", "Workshop-9")]


def test_the_page_counts_links_to_outside_against_the_parcels_links():
    first = view(PLAN).Data()["groups"][0]
    workshop = next(parcel for parcel in first if parcel["name"] == "Workshop-3")
    assert workshop["links"] == [3, 3] and workshop["from"] == [["iron_ore", "Iron Ore Source", "source"]]


def test_parcels_joined_by_links_are_one_group():
    assert FactoryPlan(PLAN).Groups() == [["p2", "p1"], ["p3"]]


@pytest.mark.parametrize("data, says", [
    ({}, "no parcels"),
    ({"parcels": []}, "Nothing was copied"),
    ({"parcels": [{"name": "x"}]}, "no id"),
    ({"parcels": [{"id": "a", "buildings": [["gearPress", -1]]}]}, "gearPress"),
])
def test_a_broken_plan_says_what_is_wrong(data, says):
    with pytest.raises(InvalidInput, match=says):
        FactoryPlan(data)


def test_the_page_shows_every_group_and_the_bridge_keeps_a_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(bridge, "LAST_PLAN", tmp_path / "last_plan.json")
    page = bridge.Bridge.Analyze(json.dumps(PLAN).encode())
    assert json.loads((tmp_path / "last_plan.json").read_text(encoding="utf-8")) == PLAN
    data = view(PLAN).Data()
    assert [len(group) for group in data["groups"]] == [2, 1] and '"groups":' in page
    with pytest.raises(InvalidInput, match="isn't readable"):
        bridge.Bridge.Analyze(b"{not json")


def test_the_game_route_table_decides_what_a_link_carries():
    assert route("source", "assembly") == route("node", "node") == route("node", "warehouse") == "unlimited"
    assert route("node", "assembly") == "nodeOutput" and route("assembly", "node") == "base"
    assert route("assembly", "connectorInput") == route("connector", "workshop") == "unlimited"


def test_a_beacon_is_read_from_its_building_id():
    assert BeaconInfo.from_building("speedBeaconT2") == ("Speed", "Tier 2")
    assert BeaconInfo.from_building("productivityBeaconT3") == ("Productivity", "Tier 3")
    assert BeaconInfo.from_building("speedBeaconT9") is None and BeaconInfo.from_building("copperSmelter") is None


def test_one_node_link_holds_32_smelters_at_half_speed_and_says_so():
    sim = CopySim(FactoryPlan(SMELTERS), Selector(INFINITE))
    run = sim.Run()
    smelters = run.kinds[0]
    assert (smelters.full, round(smelters.made, 6), round(smelters.uptime, 4)) == (32, 16, 0.5)
    plates, ore = run.items["copper_plates"], run.items["copper_ore"]
    assert (round(plates.sent_out, 6), round(ore.taken_in, 6), ore.used_full) == (16, 32, 64)
    [short] = sim.Shorts()
    assert (short.item, short.way, short.carry, short.need, short.more, short.others) == ("copper_ore", "in", 32, 64, 1, ("n",))
    opened = CopySim(FactoryPlan(SMELTERS), Selector(INFINITE), open_links=True).Run()
    assert round(opened.items["copper_plates"].sent_out, 6) == 32


def test_patch_cable_lanes_count_only_with_their_research():
    researched = CopySim(FactoryPlan(with_link(SMELTERS, 2)), Selector(INFINITE)).Run()
    assert round(researched.kinds[0].uptime, 4) == 1
    unresearched = CopySim(FactoryPlan(with_link(SMELTERS, 2)), Selector(INFINITE, research=[])).Run()
    assert round(unresearched.kinds[0].uptime, 4) == 0.5


def test_the_fix_names_more_links_and_the_fewest_lanes_that_do():
    [fix] = view(SMELTERS).Data()["answers"]["fixes"]
    assert (fix["item"], fix["more"], fix["free"], fix["parcels"], fix["lanes"]) == ("copper_ore", 1, 3, ["Copper Plates-9"], (2, 128))
    assert fix["others"] == [["Node-11", 23]]
    assert view(SMELTERS, Selector(INFINITE, research=[])).Data()["answers"]["fixes"][0]["lanes"] is None


def test_beacons_speed_the_whole_parcel_and_unknown_buildings_are_listed():
    data = {**SMELTERS, "parcels": [SMELTERS["parcels"][0], {
        **SMELTERS["parcels"][1], "buildings": [["copperSmelter", 8], ["speedBeaconT1", 2], ["mysteryMachine", 1]],
    }]}
    sim = CopySim(FactoryPlan(data), Selector(INFINITE))
    run = sim.Run()
    assert round(run.kinds[0].full, 6) == 8.64 and round(run.kinds[0].uptime, 4) == 1
    assert run.items["copper_ore"].used_full == 8 * 2 * 1.08 and run.skipped == [("c", "mysteryMachine")]


def test_the_page_answers_what_it_makes_now_and_with_links_fixed():
    answers = view(SMELTERS).Data()["answers"]
    assert answers["out"] == [["copper_plates", 16, 32]]
    assert answers["in"] == [["coal", 3.2, 6.4], ["copper_ore", 32, 64]]
    running = view(SMELTERS).Data()["groups"][0]
    assert next(parcel for parcel in running if parcel["name"] == "Copper Plates-9")["running"] == {
        "share": 0.5, "why": ["in", "copper_ore", 32, 64]}


def test_the_map_draws_parcels_where_the_game_has_them_with_the_games_sizes():
    data = json.loads(json.dumps(SMELTERS))
    for spot, parcel in enumerate(data["parcels"]):
        parcel["x"], parcel["y"] = 400 * spot, 0
    data["outside"]["src"].update(x=-480, y=0)
    plan = FactoryPlan(data)
    assert (plan.parcels["c"].x, plan.outside["src"].x, plan.outside["coal"].x) == (400, -480, None)
    m = view(data).Data()["map"]
    boxes = {box["name"]: box for box in m["boxes"]}
    smelters, node = boxes["Copper Plates-9"], boxes["Node-11"]
    assert (smelters["w"], smelters["h"], smelters["share"]) == (160, 192, 0.5)
    assert [(h["side"], h["item"], h["y"]) for h in smelters["handles"]] == [
        ("in", "copper_ore", 48), ("in", "coal", 96), ("in", None, 144), ("out", "copper_plates", 48), ("out", None, 96)]
    assert (node["x"], node["y"], node["r"]) == (28, 48, 28) and boxes["Source-4"]["shape"] == "notch"
    ore = next(line for line in m["links"] if line["from"] == (84, 48))
    assert (ore["to"], ore["flow"], ore["limit"]) == ((400, 48), 32, 32)
    assert all(boxes[name]["outside"] for name in ("Source-4", "Node-2", "Node-13"))


def test_a_copy_without_spots_has_no_map():
    assert view(SMELTERS).Data()["map"] is None
