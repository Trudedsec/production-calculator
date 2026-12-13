import pytest

from Core.Data import EMPIRE, INFINITE, PARCELS, RESEARCH, SUPPLY, Production_Chain
from Core.Data.modes import find_mode
from Core.Data.parcels import BANKED
from Core.Data.recipes import ingredients_of
from Core.Data.research import unlocked_by
from Core.errors import UnknownOption

CHAINS = {mode: Production_Chain(mode) for mode in (EMPIRE, INFINITE)}


@pytest.mark.parametrize("name, mode", [
    ("empire", EMPIRE), ("FACTORY EMPIRE", EMPIRE), (" infinite ", INFINITE), ("micro", INFINITE),
])
def test_modes_also_go_by_a_short_name(name, mode):
    assert find_mode(name).name == mode


def test_unknown_mode_lists_the_real_ones():
    with pytest.raises(UnknownOption, match="Factory Empire, Infinite"):
        find_mode("creative")


def test_recipes_follow_the_mode():
    assert Production_Chain().production_chain == CHAINS[EMPIRE].production_chain
    assert (CHAINS[EMPIRE].get_recipe("gen1_chip")["output"], CHAINS[INFINITE].get_recipe("gen1_chip")["output"]) == (1, 6)
    assert "servo" in ingredients_of(CHAINS[INFINITE].get_recipe("drone"))
    assert "dark_science" in CHAINS[INFINITE].production_chain
    assert "dark_science" not in CHAINS[EMPIRE].production_chain


@pytest.mark.parametrize("mode", CHAINS)
def test_everything_a_recipe_takes_can_be_made_or_brought_in(mode):
    chain = CHAINS[mode].production_chain
    for recipe in chain.values():
        assert all(name in chain for name in ingredients_of(recipe))
        assert all(name in chain for name in recipe.get("Byproduct", {}))
    assert BANKED <= set(chain)


def test_connection_tech_gives_more_links_to_emptier_parcels():
    parcel = PARCELS[EMPIRE]["production"]
    used = (2, 3, 8, 9, 14, 15, 20, 21, 26, 27, 32)
    assert [parcel.connections_at(slots, True) for slots in used] == [8, 7, 7, 6, 6, 5, 5, 4, 4, 3, 3]
    assert parcel.connections_at(2) == 3
    assert (parcel.room(5, connection_tech=True), parcel.room(9, connection_tech=True), parcel.room(4)) == (20, 0, 0)


def test_every_extender_takes_four_slots():
    workshop = PARCELS[INFINITE]["workshop"]
    assert [workshop.room(links, extenders=True) for links in (3, 4, 5, 7, 8)] == [16, 12, 8, 0, 0]
    assert workshop.room(4) == 0


def test_sources_double_every_rank():
    iron = SUPPLY[INFINITE]["iron_ore"]
    assert [level.rate for level in iron[:4]] == [4, 8, 16, 32]
    assert [level.cost for level in iron[:5]] == [
        {}, {"bricks": 30}, {"bricks": 120}, {"bricks": 600}, {"bricks": 1200}]
    assert SUPPLY[INFINITE]["stone"][1].cost == {"bricks": 15}


def test_hubs_stop_at_1250():
    levels = SUPPLY[EMPIRE]["iron_ore"]
    assert len(levels) == 20 and levels[-1].rate == 1250
    assert [level.rate for level in levels] == sorted(level.rate for level in levels)


@pytest.mark.parametrize("mode", CHAINS)
def test_research_only_unlocks_things_the_mode_has(mode):
    for name, research in RESEARCH.items():
        assert all(before in RESEARCH for before in research.needs)
    made = set(CHAINS[mode].production_chain)
    items = {part for part in unlocked_by(mode) if part in CHAINS[EMPIRE].production_chain or part in CHAINS[INFINITE].production_chain}
    assert items <= made
