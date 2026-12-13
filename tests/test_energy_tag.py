import pytest

from Core.Data.recipes import RECIPE_TAGS, Production_Chain, ingredients_of
from Core.Logic.RecipeBreakDown import BreakdownEngine

CHAIN = Production_Chain()
ENGINE = BreakdownEngine(CHAIN)


@pytest.mark.parametrize("item", CHAIN.production_chain)
def test_every_recipe_has_its_power_and_no_stray_tags(item):
    recipe = CHAIN.get_recipe(item)
    assert recipe["Energy"] >= 0
    assert all(name in CHAIN.production_chain for name in ingredients_of(recipe))


@pytest.mark.parametrize("item", CHAIN.production_chain)
def test_tags_never_show_up_as_ingredients(item):
    found = {
        *ENGINE.per_unit_totals(item), *ENGINE.per_unit_raw(item), *ENGINE.products_first(item),
        *(edge.ingredient for edge in ENGINE.per_unit_tree(item)),
        *CHAIN.ProdRecipeList(item), *CHAIN.ExtRecipeList(item),
    }
    assert not found & RECIPE_TAGS


@pytest.mark.parametrize("item, energy", [
    ("coal", 1), ("oil_barrel", 2), ("quartz", 8), ("iron_plates", 0), ("gears", 2),
    ("titanium_plate", 32), ("gen5_chip", 32), ("white_science", 16),
])
def test_power_matches_the_game(item, energy):
    assert CHAIN.get_recipe(item)["Energy"] == energy
