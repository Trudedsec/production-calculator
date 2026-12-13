import pytest

from Core.Data.recipes import Production_Chain
from Core.Logic.Extraction import Extractor
from Core.Logic.RecipeBreakDown import BreakdownEngine


def extractor(resource, yield_):
    return Extractor({
        "df_raw": [(resource, 3200)], "min_yield": yield_, "initial_R": resource, "initial_Qty": 1,
        "Initial_Ext_Bec_Qty": 2, "ext_tier": 4.5, "ext_eff_bonus": 0.08,
    })


def test_the_tag_is_never_treated_as_an_ingredient():
    chain = Production_Chain()
    oxygen = chain.get_recipe("oxygen")
    assert chain.ProdRecipeList("oxygen") == {"oxygen": oxygen}
    assert chain.CombinedRecipeList("oxygen") == ({"oxygen": oxygen}, {"oxygen": oxygen})
    assert chain.categorize_recipe("oxygen") == chain.categorize_recipe("coal")
    assert BreakdownEngine(chain).tree_breakdown("oxygen", 2) == []


@pytest.mark.parametrize("yield_", [0.2, 0.5, 1, 2])
def test_oxygen_ignores_yield_and_makes_half(yield_):
    assert extractor("oxygen", yield_).Rate(14, 2) == pytest.approx(36.54)


@pytest.mark.parametrize("yield_, rate", [(0.5, 36.54), (1, 73.08)])
def test_ores_still_scale_with_yield(yield_, rate):
    assert extractor("copper_ore", yield_).Rate(14, 2) == pytest.approx(rate)
