from dataclasses import replace

import pytest

from Core.Data import INFINITE
from Core.Logic.Alike import alike
from Core.Logic.Factory import Factory
from Core.Logic.FactorySim import FactorySim
from Core.Logic.Layout import Layout
from Core.Logic.Optimizer import GOALS
from Core.Logic.Selector import Selector
from Core.Logic.Tick import Wire, share


def test_places_are_alike_only_when_their_links_are():
    wires = [Wire("ore", name, "iron_ore", 32) for name in ("a", "b", "c")] + [Wire("c", "out", "iron_plates", 32)]
    same = alike({"a": 1, "b": 1, "c": 1, "d": 1, "ore": 0, "out": 2}, wires)
    assert same.stands_in == {"a": "a", "b": "a", "c": "c", "d": "d", "ore": "ore", "out": "out"}
    assert same.sizes["a"] == 2


@pytest.mark.parametrize("total", [5, 30, 200])
def test_equal_links_share_the_same_counted_or_listed(total):
    short, long = share(total, [10, 30], [3, 2])
    assert share(total, [10, 10, 10, 30, 30]) == pytest.approx([short] * 3 + [long] * 2)


def test_one_of_each_kind_runs_like_every_parcel_on_its_own(monkeypatch):
    switch = Selector(INFINITE, off=("foundry",), tiers={"beacon": 0}, power="coal")
    plan = Factory(switch).optimizer.plan("bricks", 1500, weights=GOALS["Fewest parcels"])
    layout = Layout(plan, switch)
    stone = layout.supply["stone source"]
    layout.supply["stone source"] = replace(stone, rate=stone.needed * 0.7)
    grouped = FactorySim(layout)
    assert len(grouped.works) < len(layout.parcels) / 4
    monkeypatch.setattr("Core.Logic.FactorySim.alike", lambda holds, wires: alike({name: name for name in [*holds, *layout.nodes]}, wires))
    single = FactorySim(layout)
    assert len(single.works) == len(layout.parcels) + len(layout.power)
    grouped, single = grouped.Run(1200), single.Run(1200)
    assert grouped.history == pytest.approx(single.history)
    assert grouped.power_used == pytest.approx(single.power_used) and grouped.held_back_by == single.held_back_by
    for item, carried in single.flows.items():
        assert grouped.flows[item] == pytest.approx(carried)
