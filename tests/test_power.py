import pytest

from Core.Data import COAL_PLANT, SOLAR_ARRAY, PARCELS, Reactor, TechUpgrades
from Core.Data.power import NUCLEAR_LOOP
from Core.Data.upgrades import energy_share
from Core.errors import InvalidInput, UnknownOption


# Read from the game. It multiplies by 0.96 for every tier and rounds to 2 decimals.
@pytest.mark.parametrize("tier, share", [
    *enumerate([1, .96, .92, .88, .85, .82, .78, .75, .72, .69, .66]), (15, .54), (20, .44), (30, .29),
])
def test_efficiency_matches_the_game(tier, share):
    assert energy_share(tier) == share
    if tier <= 20:
        assert TechUpgrades(energy_efficiency=f"Tier {tier}").energy_multiplier == share


def test_no_tier_means_no_upgrade():
    assert TechUpgrades().energy_multiplier == 1
    with pytest.raises(UnknownOption, match="energy efficiency tier"):
        energy_share(-1)


def test_parcel_energy():
    production, foundry = PARCELS["Factory Empire"]["production"], PARCELS["Infinite"]["foundry"]
    assert (COAL_PLANT.parcel_energy(production), COAL_PLANT.parcel_energy(foundry), SOLAR_ARRAY.parcel_energy(foundry)) == (512, 1024, 1024)


# Read from the game's own reactor function
@pytest.mark.parametrize("layout, energy, fuel", [
    ((1, 3, 22), 7926, 0.5), ((4, 3, 13), 58909, 9.19), ((8, 3, 15), 256257, 39.4),
    ((21, 3, 2), 1700944, 298.97), ((1, 0, 31), 1715, 0.5), ((4, 3, 0), 0, 9.19),
])
def test_reactor_matches_the_game(layout, energy, fuel):
    reactor = Reactor(*layout)
    assert (reactor.energy, reactor.fuel) == (energy, fuel)


def test_the_loop_returns_all_its_coolant():
    reactor = Reactor(6, 3, 5)
    used = reactor.inputs["coolant"] + reactor.fuel * NUCLEAR_LOOP["reactor_fuel_plant"]["coolant"]
    returned = sum(reactor.support[b] * NUCLEAR_LOOP[b]["output"] for b in ("fuel_recycler", "coolant_recycler"))
    assert returned == pytest.approx(used)
    assert reactor.thorium_ore == pytest.approx(reactor.fuel * 18)


def test_reactors_that_do_not_fit_say_why():
    with pytest.raises(InvalidInput, match="Cores must be at least 1"):
        Reactor(0, 1, 5)
    with pytest.raises(InvalidInput, match="coolant for 3 heat exchangers, got 4"):
        Reactor(4, 4, 4)
    with pytest.raises(InvalidInput, match="26 slots, got 27"):
        Reactor(8, 3, 16)
    with pytest.raises(InvalidInput, match="whole number"):
        Reactor(1.5, 3, 3)
