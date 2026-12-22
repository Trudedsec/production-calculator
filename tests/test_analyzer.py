import json
from pathlib import Path

import pytest

from Core.Data import INFINITE, BeaconInfo, route, source_rate
from Core.errors import InvalidInput
from Core.Gui import Bridge as bridge
from Core.Gui.AnalyzeView import AnalyzeView
from Core.Logic.Analyzer import CopySim, FactoryPlan, edit, improve, port_links, with_lanes, without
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


# INFO: One parcel of 32 copper smelters; ore comes from a Source through a node, coal from an outside node.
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


def view(data, switch=None, inputs=None):
    return AnalyzeView(FactoryPlan(data), switch or Selector(INFINITE), inputs=inputs)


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


def test_a_port_is_one_parcels_links_for_one_item_and_way():
    plan = FactoryPlan(with_link(SMELTERS, 2))
    ore = port_links(plan.every_link, "c", "in", "copper_ore")
    assert [(link.source, link.other("in"), link.lanes) for link in ore] == [("n", "n", 2)]
    assert port_links(plan.every_link, "c", "out", "copper_ore") == []
    assert [link.lanes for link in with_lanes(plan.every_link, ore, 3) if link in port_links(plan.every_link, "n", "in", "copper_ore")] == [1]
    assert len(without(plan.every_link, "n", "c", "copper_ore")) == len(plan.every_link) - 1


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
    assert (change["item"], change["way"], change["links"], change["lanes"], change["other"]) == ("copper_ore", "in", 0, 2, "Node-11")
    assert parcel["after"]["share"] == 1 and parcel["after_links"] == 3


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
    assert edit(plan, {"links": {"c": {"in:copper_ore": 3}}}).Used("c") == 3
    assert edit(plan, {"links": {"c": {"in:copper_ore": 0}}}).Used("c") == 2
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
    assert sum(change.links for change in changes if change.links > 0) == 10
    assert sum(change.lanes == 2 for change in changes) == 10
    assert not doubled(fixed)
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


# INFO: 16 parcels of 32 copper smelters, one ore link each, all fed by one Source.
def sixteen(rung, count=16):
    parcels = [{"id": "n", "name": "Node-1", "type": "node", "links": 25, "storage": 1250, "buildings": []}]
    links = [{"source": "src", "target": "n", "item": "copperOre"}]
    for spot in range(count):
        parcels.append({"id": f"c{spot}", "name": f"Copper Plates-{spot}", "type": "assembly", "slots": 32, "links": 6,
                        "storage": 384, "buildings": [["copperSmelter", 32]]})
        links += [{"source": "n", "target": f"c{spot}", "item": "copperOre"},
                  {"source": "coal", "target": f"c{spot}", "item": "coal"},
                  {"source": f"c{spot}", "target": "out", "item": "copperPlates"}]
    return {"mode": "infinite", "parcels": parcels, "links": links,
            "outside": {"src": {"name": "Source-4", "type": "source", "rung": rung, "awake": True},
                        "coal": {"name": "Node-2", "type": "node"}, "out": {"name": "Node-13", "type": "node"}}}


def doubled(plan):
    links = [(link.source, link.target, link.item) for link in plan.every_link]
    return len(links) - len(set(links))


# INFO: Eight parcels of 32 smelters on 512 ore, four on each of two ore nodes, as built in the game without patch cables.
def two_nodes(count=8):
    data = sixteen("copperOre:scale-7", count)
    data["parcels"].append({**data["parcels"][0], "id": "m", "name": "Node-3"})
    for link in data["links"]:
        if link["source"] == "n" and int(link["target"][1:]) >= count / 2:
            link["source"] = "m"
    data["links"].append({"source": "src", "target": "m", "item": "copperOre"})
    return data


def test_a_second_link_comes_from_the_other_node_never_the_same_one():
    plan, switch = FactoryPlan(two_nodes()), Selector(INFINITE, research=[])
    assert CopySim(plan, switch).Run().items["copper_plates"].sent_out == pytest.approx(128)
    fixed, changes = improve(plan, switch)
    assert sorted((change.parcel, change.other, change.links) for change in changes) == [
        (f"c{spot}", "m" if spot < 4 else "n", 1) for spot in range(8)]
    assert not doubled(fixed) and CopySim(fixed, switch).Run().items["copper_plates"].sent_out == pytest.approx(256)


def test_with_one_node_and_no_patch_cables_it_says_why_not():
    fixed, changes = improve(FactoryPlan(sixteen("copperOre:scale-7", 4)), Selector(INFINITE, research=[]))
    assert all("one link to each node" in change.why_not for change in changes) and len(changes) == 4 and not doubled(fixed)


def test_using_a_change_on_the_page_adds_just_that_link():
    switch = Selector(INFINITE, research=[])
    parcels = view(two_nodes(), switch).Data()["functions"][0]["parcels"]
    adds = [change["add"] for parcel in parcels for change in parcel["changes"]]
    assert adds[0] == ["m", "c0", "copper_ore"]
    ore = next(port for port in parcels[0]["ports"] if port["item"] == "copper_ore")
    assert (ore["links"], ore["most"]) == (1, 2)
    data = view(two_nodes(), switch, {"add": [*adds, adds[0]]}).Data()
    assert data["overview"]["out"] == [["copper_plates", 256, 256]] and data["overview"]["changes"] == 0
    typed = edit(FactoryPlan(two_nodes()), {"links": {"c0": {"in:copper_ore": 5}}})
    assert typed.Used("c0") == 4 and not doubled(typed)


def test_a_source_gives_four_doubled_once_for_each_rank():
    assert source_rate("copperOre:wake") == 4
    assert source_rate("copperOre:fixed-3") == 32
    assert source_rate("copperOre:scale-7") == 512
    assert source_rate("copperOre:infinity-17") == 4 * 2 ** 17
    assert source_rate("copperOre:scale-7", awake=False) == 0
    assert source_rate(None) is None and source_rate("copperOre:scale-99") is None


def test_ore_the_source_does_not_give_is_not_asked_for_with_more_links():
    plan = FactoryPlan(sixteen("copperOre:scale-7"))
    assert plan.outside["src"].rate == 512
    fixed, changes = improve(plan, Selector(INFINITE))
    assert changes == []
    data = view(sixteen("copperOre:scale-7")).Data()
    ore = next(row for row in data["overview"]["inputs"] if row["item"] == "copper_ore")
    assert (ore["supply"], ore["need"], ore["each"], ore["users"], ore["full"], ore["share"], ore["saved"]) == (512, 1024, 64, 16, 8, 0.5, True)
    parcel = data["functions"][0]["parcels"][0]
    assert parcel["now"]["why"] == ["input", "copper_ore", 512, 1024] and parcel["now"]["share"] == 0.5


@pytest.mark.parametrize("parcels, more", [(17, 0), (16, 10)])
def test_quartz_to_spare_is_counted_in_whole_silicon_buildings(parcels, more):
    data = sixteen("quartz:scale-7", parcels)
    data = json.loads(json.dumps(data).replace("copperOre", "quartz").replace("copperPlates", "silicon"))
    for parcel in data["parcels"]:
        if parcel.get("buildings"):
            parcel["buildings"] = [["siliconFurnace", 10]]
    quartz = next(row for row in view(data).Data()["overview"]["inputs"] if row["item"] == "quartz")
    assert (quartz["supply"], quartz["need"], quartz["building"], quartz["more"]) == (512, parcels * 30, 3, more)


def test_more_links_are_asked_for_only_while_the_source_has_ore_to_spare():
    switch = Selector(INFINITE)
    fixed, changes = improve(FactoryPlan(sixteen("copperOre:scale-7", 4)), switch)
    assert [change.lanes for change in changes] == [2, 2, 2, 2]
    assert CopySim(fixed, switch).Run().items["copper_plates"].sent_out == pytest.approx(128)
    fixed, changes = improve(FactoryPlan(sixteen("copperOre:scale-8")), switch)
    assert len(changes) == 16 and CopySim(fixed, switch).Run().items["copper_plates"].sent_out == pytest.approx(512)


# INFO: One rocket part maker, short of control units, next to a parcel of smelters that is steady from the start.
def rockets(units):
    smelters = sixteen("copperOre:scale-8", 1)
    needs = {"fuelCell": 1, "lightDensityStructures": 1, "rocketControlUnit": units}
    data = {
        **smelters,
        "parcels": [*smelters["parcels"], {"id": "r", "name": "Rocket", "type": "foundry", "slots": 64, "links": 5, "storage": 512,
                                           "buildings": [["rocketPartAssembly", 1]]}],
        "links": [*smelters["links"], {"source": "r", "target": "out", "item": "rocketParts"},
                  *({"source": item, "target": "r", "item": item} for item in needs)],
        "outside": {**smelters["outside"], **{item: {"name": item, "type": "node"} for item in needs}},
    }
    return CopySim(FactoryPlan(data), Selector(INFINITE), supply=needs)


@pytest.mark.parametrize("units", [0.0015, 0.005, 0.1])
def test_a_slow_parcel_is_waited_for_next_to_a_steady_one(units):
    run = rockets(units).Run()
    assert next(kind.made for kind in run.kinds if kind.item == "rocket_parts") == pytest.approx(units / 4, rel=0.005)


def test_a_run_needs_at_least_two_ticks():
    with pytest.raises(InvalidInput, match="Ticks"):
        rockets(1).Run(1)


def test_a_parcel_that_never_gets_an_input_isnt_waited_for():
    run = rockets(0).Run()
    assert run.ticks == 2000 and next(kind.made for kind in run.kinds if kind.item == "rocket_parts") == 0


def test_low_power_counts_the_input_that_was_really_taken():
    sim = CopySim(FactoryPlan({
        "mode": "infinite",
        "parcels": [{"id": "g", "name": "Gears", "type": "workshop", "slots": 16, "links": 3, "storage": 256, "buildings": [["gearPress", 8]]}],
        "links": [{"source": "in", "target": "g", "item": "ironPlates"}, {"source": "g", "target": "out", "item": "gears"}],
    }), Selector(INFINITE), energy=4)
    plates = sim.Run().items["iron_plates"]
    assert plates.used == pytest.approx(plates.taken_in, rel=0.01) and plates.used > 0


def test_a_typed_supply_beats_the_rank_in_the_save():
    data = view(sixteen("copperOre:scale-7"), inputs={"supply": {"src": 1024}}).Data()
    ore = next(row for row in data["overview"]["inputs"] if row["item"] == "copper_ore")
    assert (ore["supply"], ore["share"], ore["saved"]) == (1024, 1, False)
    assert data["overview"]["out"] == [["copper_plates", 256, 512]]


def test_a_source_keeps_what_isnt_taken_up_to_its_storage_like_the_game():
    data = sixteen("copperOre:scale-7", 4)
    data["outside"]["src"]["storage"] = 5000
    plan = FactoryPlan(data)
    assert (plan.outside["src"].rate, plan.outside["src"].storage) == (512, 5000)
    banked, unbanked = CopySim(plan, Selector(INFINITE)), CopySim(FactoryPlan(sixteen("copperOre:scale-7", 4)), Selector(INFINITE))
    for sim in (banked, unbanked):
        assert sim.Run().items["copper_plates"].sent_out == pytest.approx(64)
    assert banked.stocks["src"]["copper_ore"] == pytest.approx(5000 - 128) and unbanked.stocks["src"]["copper_ore"] == pytest.approx(512 - 128)
