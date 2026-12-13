from collections import defaultdict

import pytest

from Core.Data import EXTRACTED_RESOURCES, Production_Chain
from Core.errors import CycleError, InvalidInput, RecipeNotFound
from Core.Logic.RecipeBreakDown import BreakdownEngine, BreakdownManager

CRAFTED = [p for p in Production_Chain().production_chain if p not in EXTRACTED_RESOURCES]


@pytest.fixture
def engine():
    return BreakdownEngine(Production_Chain())


@pytest.fixture
def manager(tmp_path):
    return BreakdownManager(Production_Chain(), temp_dir=str(tmp_path))


def test_totals_by_hand(engine):
    # 2 chips: 4 silicon, 6 cables -> 3 copper plates
    assert engine.total_requirements("gen1_chip", 2) == pytest.approx({
        "gen1_chip": 2, "silicon": 4, "copper_cables": 6, "copper_plates": 3,
        "quartz": 12, "copper_ore": 6, "coal": 4 * 0.25 + 3 * 0.2,
    })


@pytest.mark.parametrize("product", CRAFTED)
def test_totals_agree_with_raw_and_tree(engine, product):
    totals = engine.total_requirements(product, 7)

    raw = {k: v for k, v in totals.items() if engine.is_raw(k)}
    assert raw == pytest.approx(engine.raw_requirements(product, 7))

    from_tree = defaultdict(float, {product: 7})
    for edge in engine.tree_breakdown(product, 7):
        from_tree[edge.ingredient] += edge.qty_per_1
    assert totals == pytest.approx(dict(from_tree))


def test_totals_reject_bad_input(engine):
    with pytest.raises(RecipeNotFound):
        engine.total_requirements("gen1 chip", 1)
    with pytest.raises(InvalidInput):
        engine.total_requirements("gen1_chip", 0)


def test_totals_report_a_recipe_loop():
    chain = Production_Chain()
    chain.production_chain["silicon"] = {"gen1_chip": 1, "output": 1}
    with pytest.raises(CycleError, match="silicon.*->.*gen1_chip|gen1_chip.*->.*silicon"):
        BreakdownEngine(chain).total_requirements("gen1_chip", 1)


def test_raw_item_needs_itself(engine):
    assert engine.raw_requirements("copper_ore", 100) == {"copper_ore": 100}
    assert engine.total_requirements("copper_ore", 100) == {"copper_ore": 100}


def test_changing_a_result_does_not_damage_the_cache(engine):
    for call in (engine.tree_breakdown, engine.raw_requirements, engine.total_requirements):
        before = call("gears", 1)
        size = len(before)
        before.clear()
        assert len(call("gears", 1)) == size > 0


def test_producer_table_says_what_each_row_is_for(manager):
    df = manager.get_Prod_BrkDwn("gen1_chip", 1)
    assert list(df.columns) == ["Source Product", "Ingredient", "Amount", "Type", "Level"]

    types = dict(zip(df["Ingredient"], df["Type"]))
    assert types["copper_cables"] == "Crafted"
    assert types["copper_ore"] == "Raw Material"
    assert set(df.loc[df["Ingredient"] == "coal", "Source Product"]) == {"silicon", "copper_plates"}
