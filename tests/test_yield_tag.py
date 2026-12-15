import pytest

from Core.Data import Production_Chain
from Core.Logic.ExtEng import ExtEng
from Core.Logic.RecipeBreakDown import BreakdownEngine


def made(resource, yield_):
    engine = ExtEng({"df_raw": [(resource, 3200)], "min_yield": yield_, "ext_tier": 4.5, "ext_bec_tier": "Tier 2"})
    return engine.Setup(resource, 14, 2).output


def test_the_tag_is_never_treated_as_an_ingredient():
    chain = Production_Chain()
    oxygen = chain.get_recipe("oxygen")
    assert chain.ProdRecipeList("oxygen") == {"oxygen": oxygen}
    assert chain.CombinedRecipeList("oxygen") == ({"oxygen": oxygen}, {"oxygen": oxygen})
    assert chain.categorize_recipe("oxygen") == chain.categorize_recipe("coal")
    assert BreakdownEngine(chain).tree_breakdown("oxygen", 2) == []


@pytest.mark.parametrize("yield_", [0.2, 0.5, 1, 2])
def test_oxygen_ignores_yield_and_makes_half(yield_):
    assert made("oxygen", yield_) == pytest.approx(36.54)


@pytest.mark.parametrize("yield_, rate", [(0.5, 36.54), (1, 73.08)])
def test_ores_still_scale_with_yield(yield_, rate):
    assert made("copper_ore", yield_) == pytest.approx(rate)
