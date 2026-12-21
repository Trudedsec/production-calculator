import pytest

from Core.Data import EMPIRE, GAME_FOLDERS, progress
from Core.errors import InvalidInput, NotAvailable, UnknownOption
from Core.Logic.Selector import Selector, Weights


def test_everything_is_on_unless_you_say_so():
    switch = Selector()
    assert switch.mode.name == EMPIRE
    assert all(part.will for part in switch.parts.values())
    assert list(Selector("infinite").parcels) == ["workshop", "assembly", "foundry"]


def test_switched_off_is_not_the_same_as_locked():
    switch = Selector("infinite", research=["Beacon Tech", "Assembly Parcel"], off=["assembly", "speed_beacon"])
    assert (switch.part("assembly").status, switch.part("foundry").status) == ("off", "locked")
    assert (switch.part("speed_beacon").status, switch.part("productivity_beacon").status) == ("off", "on")
    assert list(switch.parcels) == ["workshop"] and list(switch.beacons) == ["Productivity"]
    assert switch.part("foundry").why == "needs Foundry Parcel"
    assert set(switch.table()["Status"]) == {"on", "off", "locked"}


def test_research_brings_what_comes_before_it():
    switch = Selector(research="improved electronics")
    assert switch.research == {"Improved Electronics", "Basic Electronics", "Steel Making"}
    assert switch.can("gen2_chip") and not switch.can("gen3_chip")


def test_it_says_what_is_missing():
    switch = Selector(research=["Silicon Production Tech", "Basic Electronics"], off="bricks")
    assert switch.missing("blue_science") == {}
    assert switch.missing("green_science") == {"bricks": "switched off"}
    with pytest.raises(NotAvailable, match="needs Improved Electronics: .*gen2_chip.*; needs Aluminium Production Tech: aluminum"):
        switch.require("gen2_chip")


def test_tiers_can_be_held_back():
    assert Selector().tiers == {
        "beacon": 3, "patch_cable": 0, "edge_throughput": 3, "node_output": 5, "hub_ports": 9,
        "energy_efficiency": 20, "supply": 19,
    }
    switch = Selector(tiers={"beacon": 1, "node_output": 2, "energy_efficiency": 5, "hub_ports": 0})
    assert switch.beacons == {"Speed": 0.04, "Productivity": 0.02}
    assert (switch.limits.parcel_limit, switch.limits.output_limit) == (32, 256)
    assert (switch.energy_multiplier, switch.ports) == (0.82, 7)
    with pytest.raises(NotAvailable, match="needs the research 'Beacon Tech 2'"):
        Selector(research=["Beacon Tech"], tiers={"beacon": 2})
    with pytest.raises(NotAvailable, match="goes up to tier 0 in Infinite"):
        Selector("infinite", tiers={"hub_ports": 1})


def test_patch_cables():
    limits = [Selector("infinite", tiers={"patch_cable": tier}).limits for tier in (0, 1, 2)]
    assert [(limit.parcel_limit, limit.output_limit) for limit in limits] == [(32, 32), (128, 128), (384, 384)]
    assert Selector("infinite", off=["patch_cable"]).limits.output_limit == 32
    assert (Selector("infinite").lanes, Selector("infinite", off=["patch_cable"]).lanes, Selector("empire").lanes) == (3, 1, 1)


def test_dark_science_keeps_adding_energy_efficiency():
    assert Selector("infinite", tiers={"energy_efficiency": 30}).energy_multiplier == 0.29
    with pytest.raises(NotAvailable):
        Selector("empire", tiers={"energy_efficiency": 21})


def test_power():
    assert Selector("infinite", power="solar").power == "solar"
    assert Selector(power="own").power == "own"
    with pytest.raises(NotAvailable, match="solar power inside the factory in Infinite"):
        Selector("empire", power="solar")
    with pytest.raises(NotAvailable, match="can't run on solar: needs Improved Electronics"):
        Selector("infinite", research=["Steel Making"], power="solar")
    with pytest.raises(UnknownOption, match="power source 'wind'"):
        Selector(power="wind")


def test_parts_of_the_other_mode_are_named():
    with pytest.raises(NotAvailable, match="'dark_science' is only in Infinite"):
        Selector("empire").require("dark_science")
    with pytest.raises(NotAvailable, match="'foundry' is only in Infinite"):
        Selector("empire", off=["foundry"])
    with pytest.raises(NotAvailable, match="'Connection Tech' is only in Factory Empire"):
        Selector("infinite", research=["Connection Tech"])
    with pytest.raises(UnknownOption, match="Did you mean 'speed_beacon'"):
        Selector(off=["speed beacon"])


def test_bad_settings():
    with pytest.raises(InvalidInput, match="nothing to build in"):
        Selector("infinite", off=["workshop", "assembly", "foundry"])
    with pytest.raises(InvalidInput, match="Headroom"):
        Selector(headroom=-0.1)
    with pytest.raises(InvalidInput, match="Weight 'energy'"):
        Weights(energy=-1)


@pytest.mark.skipif(not any((folder / "index.html").is_file() for folder in GAME_FOLDERS), reason="the game isn't installed")
def test_research_past_the_games_real_limits_is_known_and_changes_nothing():
    done = [f"edgeThroughputResearchTier{tier}" for tier in range(1, 6)] + [f"maxInputOutputParcelsTier{tier}" for tier in range(1, 11)]
    research, _, unknown = progress(done, EMPIRE)
    assert unknown == [] and {"Edge Throughput Tier 5", "Input/Output Parcels Limit Tier 10"} <= set(research)
    switch = Selector(EMPIRE, research)
    assert switch.tiers["edge_throughput"] == 3 and switch.ports == 16
