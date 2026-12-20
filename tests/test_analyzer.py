import json

import pytest

from Core.errors import InvalidInput
from Core.Gui import Bridge as bridge
from Core.Gui.AnalyzeView import AnalyzeView
from Core.Logic.Analyzer import FactoryPlan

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
    first = AnalyzeView(FactoryPlan(PLAN)).Data()["groups"][0]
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
    data = AnalyzeView(FactoryPlan(PLAN)).Data()
    assert [len(group) for group in data["groups"]] == [2, 1] and '"groups":' in page
    with pytest.raises(InvalidInput, match="isn't readable"):
        bridge.Bridge.Analyze(b"{not json")
