from Core.Data import INFINITE, OWN_POWER
from Core.Logic.Selector import Selector
from Core.Logic.Unlocks import EVERYTHING, Unlocks

EARLY = Selector(INFINITE, ["Steel Making"], power=OWN_POWER)


def test_research_that_helps():
    found = {unlock.research: unlock for unlock in Unlocks(EARLY).For("bricks", 1024)}
    assembly = found["Assembly Parcel"]
    assert assembly.steps == ["Basic Electronics", "Assembly Parcel"] and assembly.after < assembly.now * 0.6
    assert found[EVERYTHING].after < assembly.after
    assert "Foundry Parcel" not in found


def test_research_that_gives_a_source_its_last_level_reaches_the_rate():
    found = {unlock.research: unlock for unlock in Unlocks(EARLY.Split(16)).For("bricks", 262144 / 16)}
    assert found["Patch Cables"].reaches and not found["Assembly Parcel"].reaches


def test_nothing_helps_when_everything_is_researched():
    assert Unlocks(Selector(INFINITE)).For("bricks", 1024) == []


def test_what_a_product_still_needs():
    assert EARLY.Ahead("bricks") == []
    ahead = EARLY.Ahead("gen1_chip")
    assert ahead == ["Copper Production Tech", "Silicon Production Tech", "Basic Electronics"]
    assert EARLY.With(ahead).missing("gen1_chip") == {} and EARLY.With(ahead).power == OWN_POWER
