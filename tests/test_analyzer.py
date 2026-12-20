import json
from pathlib import Path

import pytest

from Core.Data import INFINITE, BeaconInfo, route
from Core.errors import InvalidInput
from Core.Gui import Bridge as bridge
from Core.Gui.AnalyzeView import AnalyzeView
from Core.Logic.Analyzer import CopySim, FactoryPlan, edit, improve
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
    parcels = [parcel for fn in view(PLAN).Data()["functions"] for parcel in fn["parcels"]]
    workshop = next(parcel for parcel in parcels if parcel["name"] == "Workshop-3")
    ore = next(port for port in workshop["ports"] if port["item"] == "iron_ore")
    assert workshop["links"] == [3, 3] and (ore["way"], ore["links"], ore["other"]) == ("in", 1, ["Iron Ore Source"])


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


def test_the_page_keeps_the_copy_and_the_bridge_runs_it_again_with_inputs(tmp_path, monkeypatch):
    monkeypatch.setattr(bridge, "LAST_PLAN", tmp_path / "last_plan.json")
    page = bridge.Bridge.Analyze(json.dumps(SMELTERS).encode())
    assert json.loads((tmp_path / "last_plan.json").read_text(encoding="utf-8")) == SMELTERS
    assert '"functions":' in page and '"copy":' in page and "/analyze/data" in page
    again = bridge.Bridge.Rerun(json.dumps({"copy": SMELTERS, "inputs": {"supply": {"src": 20}}}).encode())
    assert again["inputs"]["supply"] == {"src": 20} and again["overview"]["out"] == [["copper_plates", 10, 10]]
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


def smelters_of(data):
    return next(parcel for fn in data["functions"] for parcel in fn["parcels"] if parcel["name"] == "Copper Plates-9")


def test_each_parcel_gets_its_change_and_what_it_does_after():
    parcel = smelters_of(view(SMELTERS).Data())
    assert parcel["now"] == {"made": {"copper_plates": 16}, "total": 16, "share": 0.5, "why": ["in", "copper_ore", 32, 64]}
    [change] = parcel["changes"]
    assert (change["item"], change["way"], change["links"], change["other"]) == ("copper_ore", "in", 1, "Node-11")
    assert parcel["after"]["share"] == 1 and parcel["after_links"] == 4


def test_with_no_links_free_the_change_is_lanes_or_says_why_not():
    full = {**SMELTERS, "parcels": [SMELTERS["parcels"][0], {**SMELTERS["parcels"][1], "links": 3}]}
    [change] = smelters_of(view(full).Data())["changes"]
    assert (change["links"], change["lanes"]) == (0, 2)
    [change] = smelters_of(view(full, Selector(INFINITE, research=[])).Data())["changes"]
    assert change["why_not"] == "no links free on Copper Plates-9"


def test_beacons_speed_the_whole_parcel_and_unknown_buildings_are_listed():
    data = {**SMELTERS, "parcels": [SMELTERS["parcels"][0], {
        **SMELTERS["parcels"][1], "buildings": [["copperSmelter", 8], ["speedBeaconT1", 2], ["mysteryMachine", 1]],
    }]}
    sim = CopySim(FactoryPlan(data), Selector(INFINITE))
    run = sim.Run()
    assert round(run.kinds[0].full, 6) == 8.64 and round(run.kinds[0].uptime, 4) == 1
    assert run.items["copper_ore"].used_full == 8 * 2 * 1.08 and run.skipped == [("c", "mysteryMachine")]


def test_the_overview_answers_what_it_makes_now_and_after_the_changes():
    overview = view(SMELTERS).Data()["overview"]
    assert overview["out"] == [["copper_plates", 16, 32]]
    assert overview["in"] == [["coal", 3.2, 6.4], ["copper_ore", 32, 64]]
    assert [(end["name"], end["now"], end["after"]) for end in overview["ends"]] == [("Source-4", 32, 64), ("Node-2", 3.2, 6.4)]


def test_a_players_edits_change_buildings_links_lanes_and_cut_links():
    plan = FactoryPlan(SMELTERS)
    more = edit(plan, {"links": {"c": {"in:copper_ore": 3}}})
    assert more.Used("c") == 5 and edit(more, {"links": {"c": {"in:copper_ore": 1}}}).Used("c") == 3
    laned = edit(plan, {"lanes": {"c": {"in:copper_ore": 2}}})
    assert [link.lanes for link in laned.links if link.item == "copper_ore"] == [2]
    fewer = edit(plan, {"buildings": {"c": [["copperSmelter", 16]]}})
    assert fewer.parcels["c"].buildings == (("copperSmelter", 16),) and plan.parcels["c"].buildings == (("copperSmelter", 32),)
    assert edit(plan, {"cut": [["n", "c", "copper_ore"]]}).Used("c") == 2


def test_what_comes_in_and_the_power_can_be_told():
    plan = FactoryPlan(SMELTERS)
    assert round(CopySim(plan, Selector(INFINITE), supply={"src": 20}).Run().kinds[0].made, 6) == 10
    cables = {**SMELTERS, "parcels": [SMELTERS["parcels"][0], {**SMELTERS["parcels"][1], "buildings": [["cableExtruder", 32]]}],
              "links": [{"source": "src", "target": "c", "item": "copperPlates"}, {"source": "c", "target": "out", "item": "copperCables"}]}
    half = CopySim(FactoryPlan(cables), Selector(INFINITE), energy=7.04).Run()
    assert (round(half.kinds[0].made, 6), round(half.power_share, 4)) == (16, 0.25)


def test_on_a_real_copy_it_finds_the_links_and_the_node_link_to_take_out():
    copy = json.loads((Path(__file__).parent / "copper_cables_copy.json").read_text(encoding="utf-8"))
    plan, switch = FactoryPlan(copy), Selector(INFINITE)
    assert CopySim(plan, switch).Run().items["copper_cables"].sent_out == 320
    fixed, changes = improve(plan, switch)
    names = {name: parcel.name for name, parcel in plan.parcels.items()}
    assert sum(change.links for change in changes if change.links > 0) == 20
    assert [(names[c.parcel], names[c.other]) for c in changes if c.links < 0] == [("Node-57", "Node-58")]
    after = CopySim(fixed, switch).Run()
    assert round(after.items["copper_cables"].sent_out, 6) == 640 and min(kind.uptime for kind in after.kinds) == 1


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
