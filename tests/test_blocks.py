import pytest

from Core.Data import INFINITE, OWN_POWER
from Core.Gui.TreeView import TreeView
from Core.Logic.Factory import Factory
from Core.Logic.Optimizer import GOALS
from Core.Logic.Selector import Selector
from Core.Logic.SupEng import SupEng

EARLY = Selector(INFINITE, ["Steel Making"], power=OWN_POWER)


def test_a_huge_factory_is_planned_as_equal_blocks():
    factory = Factory(EARLY)
    plans = factory.Projected("bricks", 131072)
    first = plans["Fewest parcels"]
    whole = factory.optimizer.plan("bricks", 131072, weights=GOALS["Fewest parcels"])
    assert first.works and first.copies > 1
    assert first.plan.rate * first.copies == pytest.approx(131072)
    assert whole.parcels <= first.plan.parcels * first.copies <= whole.parcels + first.copies
    assert first.layout.problems() == []
    assert first.plan.supply["stone"].rate * first.copies == 262144
    data = TreeView(plans).Data()
    assert data["copies"] == first.copies and data["asked"] == pytest.approx(131072)


def test_small_factories_stay_whole():
    assert Factory(EARLY).Copies("bricks", 1024) == 1


def test_blocks_share_one_source_and_its_cost():
    whole, block = SupEng({"switch": EARLY}), SupEng({"switch": EARLY.Split(4)})
    one, part = whole.Best("stone", 4000), block.Best("stone", 1000)
    assert part.level == one.level and part.rate * 4 == one.rate
    assert {item: qty * 4 for item, qty in part.cost.items()} == one.cost
    assert block.Most("stone") * 4 == whole.Most("stone")


def test_too_little_stone_plans_what_there_is():
    factory = Factory(EARLY)
    assert factory.Within("bricks", 262144) == pytest.approx(131072)
    assert factory.Within("bricks", 1024) == 1024
