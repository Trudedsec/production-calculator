import math

import pytest

from Core.Data import Production_Chain, TechUpgrades
from Core.errors import InvalidInput, NoUsableOption, UnknownOption
from Core.Logic.ExtEng import ExtEng
from Core.Logic.Nodes import NodeLimits
from Core.Logic.Optimizer import Optimizer, ParcelOption
from Core.Logic.ProdEng import ProdEng

CHAIN = Production_Chain()
LIMITS = NodeLimits(32, 40)
MINERS = ExtEng({"df_raw": [], "min_yield": 0.5, "ext_tier": 4.5, "ext_bec_tier": "Tier 3"})
MAKERS = ProdEng({"df_prod": [], "prod_bec_qty": 0, "prod_bec_tier": "Tier 3", "limits": LIMITS})


def optimizer(**changes):
    return Optimizer(CHAIN, **{
        "extract": MINERS.Setups, "produce": MAKERS.Setups, "limits": LIMITS, **changes,
    })


@pytest.mark.parametrize("tier, share", list(enumerate([1, .96, .92, .88, .85, .82, .78, .75, .72, .69, .66])))
def test_efficiency_matches_the_game(tier, share):
    assert TechUpgrades(energy_efficiency=f"Tier {tier}").energy_multiplier == share
    assert TechUpgrades(energy_efficiency=tier).get_tech_data().energy_multiplier == share


def test_no_tier_means_no_upgrade():
    assert TechUpgrades().energy_multiplier == 1
    with pytest.raises(UnknownOption, match="energy efficiency tier '11'"):
        TechUpgrades(energy_efficiency=11).energy_multiplier


@pytest.mark.parametrize("product, rate", [("gears", 250), ("oxygen", 50), ("coal", 500), ("white_science", 250)])
@pytest.mark.parametrize("multiplier", [1, 0.66])
def test_plan_powers_itself(product, rate, multiplier):
    plan = optimizer(energy_multiplier=multiplier).plan(product, rate)
    demand = multiplier * sum(s.parcels * s.option.energy for s in plan.steps.values())
    assert plan.energy == pytest.approx(demand)
    assert plan.power.plants * 16 >= demand > (plan.power.plants - 1) * 16
    assert plan.power.parcels == math.ceil(plan.power.plants / 32)
    assert plan.parcels == sum(s.parcels for s in plan.steps.values()) + plan.power.parcels

    # The mines cover the product, the recipes and the plants
    in_recipes = sum(
        s.option.inputs.get("coal", 0) * s.needed / s.option.output for s in plan.steps.values()
    ) + (rate if product == "coal" else 0)
    coal = plan.steps["coal"]
    assert coal.needed == pytest.approx(in_recipes + demand / 32)
    assert coal.parcels * coal.option.output >= coal.needed - 1e-3


def test_efficiency_makes_the_whole_factory_smaller():
    plain = optimizer().plan("white_science", 250)
    upgraded = optimizer(energy_multiplier=0.66).plan("white_science", 250)
    assert upgraded.energy < plain.energy
    assert upgraded.parcels < plain.parcels


def test_own_power_supply():
    plan = optimizer(coal_power=False, energy_multiplier=0.5).plan("oxygen", 50)
    assert plan.power is None
    assert list(plan.steps) == ["oxygen"]
    assert plan.energy == sum(s.parcels * s.option.energy for s in plan.steps.values()) / 2


def test_coal_that_can_not_power_itself():
    hungry = [ParcelOption("coal", 2, 9.5, 1, beacons=14, beacon_type="Speed", energy=700)]
    extract = lambda item: hungry if item == "coal" else MINERS.Setups(item)
    with pytest.raises(NoUsableOption, match="power itself"):
        optimizer(extract=extract).plan("gears", 10)
    with pytest.raises(InvalidInput, match="Energy multiplier"):
        optimizer(energy_multiplier=0)
