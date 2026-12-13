import pytest

from Core.Data import COAL_PLANT, SOLAR_ARRAY, Reactor
from Core.Data.power import NUCLEAR_LOOP
from Core.errors import InvalidInput


def test_parcel_energy():
    assert (COAL_PLANT.parcel_energy, SOLAR_ARRAY.parcel_energy) == (512, 192)


# Read from the game's own reactor function
@pytest.mark.parametrize("layout, energy, fuel", [
    ((1, 3, 22), 7926, 0.5), ((4, 9, 13), 93092, 9.19), ((8, 11, 7), 371718, 39.4),
    ((21, 3, 2), 1700944, 298.97), ((1, 0, 31), 1715, 0.5), ((4, 10, 0), 0, 9.19),
])
def test_reactor_matches_the_game(layout, energy, fuel):
    reactor = Reactor(*layout)
    assert (reactor.energy, reactor.fuel) == (energy, fuel)


def test_the_loop_returns_all_its_coolant():
    reactor = Reactor(8, 11, 7)
    used = reactor.inputs["coolant"] + reactor.fuel * NUCLEAR_LOOP["reactor_fuel_plant"]["coolant"]
    returned = sum(reactor.support[b] * NUCLEAR_LOOP[b]["output"] for b in ("fuel_recycler", "coolant_recycler"))
    assert returned == pytest.approx(used)
    assert reactor.thorium_ore == pytest.approx(39.4 * 18)


@pytest.mark.parametrize("layout, message", [
    ((0, 5, 5), "Cores must be at least 1"), ((4, 16, 4), "15 heat exchangers"),
    ((8, 11, 8), "26 slots, got 27"), ((8, 0, 25), "32 slots, got 33"), ((1.5, 3, 3), "whole number"),
])
def test_layouts_that_do_not_fit_say_why(layout, message):
    with pytest.raises(InvalidInput, match=message):
        Reactor(*layout)
