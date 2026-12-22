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


def test_quartz_supports_by_hand(engine):
    supported = engine.supported_by("quartz", 256)
    assert supported["silicon"] == 85
    assert supported["gen1_chip"] == 42
    assert "quartz" not in supported and "iron_plates" not in supported


@pytest.mark.parametrize("product", ["gen1_chip", "blue_science", "drone"])
def test_supported_rate_fits_and_one_more_building_would_not(engine, product):
    made = engine.supported_by("quartz", 256)[product]
    each = engine.production_chain.get_recipe(product)["output"]
    assert made / each == pytest.approx(round(made / each))
    assert engine.total_requirements(product, made)["quartz"] <= 256 + 1e-6
    assert engine.total_requirements(product, made + each)["quartz"] > 256


def test_what_is_left_counts_only_as_whole_buildings(engine):
    full = engine.reach("quartz", 512, "silicon", 170)
    assert (full.most, full.left, full.more) == (170, pytest.approx(2), 0)
    assert engine.reach("quartz", 512, "silicon", 160).more == 10
    assert engine.reach("quartz", 2, "silicon", 1).most == pytest.approx(2 / 3)
    assert engine.supported_by("iron_ore", 512)["iron_plates"] == 256


def test_supported_works_from_a_made_item_and_counts_steps(engine):
    assert engine.supported_by("silicon", 10)["gen1_chip"] > 0
    steps = engine.steps_away("quartz")
    assert (steps["silicon"], steps["gen1_chip"], steps["blue_science"]) == (1, 2, 2)


def test_supported_rejects_bad_input(engine):
    with pytest.raises(RecipeNotFound):
        engine.supported_by("quarts", 1)
    with pytest.raises(InvalidInput):
        engine.supported_by("quartz", 0)


def test_supported_table_leaves_the_item_out_of_also_needs(manager):
    df = manager.get_Supported("quartz", 256)
    assert list(df.columns) == ["Product", "Supported", "Steps", "Also needs"]
    assert df.iloc[0]["Steps"] == 1
    assert not df["Also needs"].str.contains("quartz").any()


def test_reach_iron_ore_to_steel_by_hand(engine):
    short = engine.reach("iron_ore", 256, "steel", 32)
    assert (short.needs, short.most, short.can, short.left) == (pytest.approx(320), 25, False, pytest.approx(-64))
    assert short.between == pytest.approx({"iron_plates": 160}) and short.also == pytest.approx({"coal": 32})
    enough = engine.reach("iron_ore", 320, "steel", 32)
    assert enough.can and enough.left == pytest.approx(0)


def test_reach_most_matches_supported_by(engine):
    assert engine.reach("quartz", 256, "gen2_chip", 1).most == pytest.approx(engine.supported_by("quartz", 256)["gen2_chip"])


def test_reach_rejects_a_product_not_made_from_the_item(engine):
    with pytest.raises(InvalidInput):
        engine.reach("iron_ore", 256, "silicon", 1)
    with pytest.raises(InvalidInput):
        engine.reach("steel", 10, "steel", 1)


def test_extracted_resources_are_complexity_0_and_their_first_products_complexity_1():
    chain = Production_Chain()
    assert chain.categorize_recipe("coal") == chain.COMPLEXITY_0
    assert chain.categorize_recipe("iron_plates") == chain.COMPLEXITY_1
    assert set(chain.get_all_recipes_by_complexity(chain.COMPLEXITY_0)) == set(EXTRACTED_RESOURCES)


@pytest.mark.parametrize("mode", ["Factory Empire", "Infinite"])
def test_the_extracted_resources_are_the_recipes_with_no_ingredients(mode):
    assert Production_Chain(mode).extracted_resources == set(EXTRACTED_RESOURCES)
