from collections import defaultdict

import pytest

from Core.errors import InvalidInput, NotAvailable, NoUsableOption, RecipeNotFound
from Core.Logic.Optimizer import GOALS, Optimizer, Weights
from Core.Logic.Selector import Selector

OPTIMIZERS = {mode: Optimizer(Selector(mode)) for mode in ("empire", "infinite")}


def optimizer(mode="empire", **how):
    return Optimizer(Selector(mode, **how))


@pytest.mark.parametrize("mode, product, rate", [
    ("empire", "gears", 3), ("empire", "drone", 200), ("empire", "yellow_science", 250), ("empire", "rocket_parts", 1),
    ("infinite", "gears", 3), ("infinite", "drone", 200), ("infinite", "white_science", 250), ("infinite", "dark_science", 10),
])
def test_everything_a_step_takes_is_made(mode, product, rate):
    for plan in OPTIMIZERS[mode].Projected(product, rate).values():
        assert plan.is_valid()
        used = defaultdict(float, {product: rate, "coal": plan.power.coal})
        on_the_side = defaultdict(float, {"coal_ash": plan.power.coal_ash})
        for step in plan.steps.values():
            assert step.spare >= -1e-3 and step.option.fits
            for item, qty in step.option.inputs.items():
                used[item] += qty * step.uptime * step.parcels
            for item, qty in step.option.byproducts.items():
                on_the_side[item] += qty * step.uptime * step.parcels
        for item, amount in used.items():
            made = plan.byproducts.get(item, 0.0)
            made += plan.steps[item].needed if item in plan.steps else 0.0
            made += plan.supply[item].needed if item in plan.supply else 0.0
            assert made == pytest.approx(amount, rel=1e-4, abs=1e-4), item
        for item, amount in plan.byproducts.items():
            assert amount <= on_the_side[item] + 1e-3


@pytest.mark.parametrize("mode", OPTIMIZERS)
def test_every_goal_is_the_best_at_its_own_thing(mode):
    plans = OPTIMIZERS[mode].Projected("drone", 200)
    assert list(plans) == ["Fewest parcels", "Least power", "Least raw"]
    assert plans["Fewest parcels"].parcels == min(plan.parcels for plan in plans.values())
    assert plans["Least power"].energy == min(plan.energy for plan in plans.values())
    assert plans["Least raw"].raw == min(plan.raw for plan in plans.values())


def test_ingredients_out_of_parcels_that_mostly_wait_count_for_what_they_cost():
    # Their beacons never stop, so saving 300 power on the last step made everything before it cost 800 more
    plans = OPTIMIZERS["infinite"].Projected("white_science", 250)
    assert plans["Least power"].energy < 3700
    assert plans["Least power"].energy < plans["Fewest parcels"].energy


@pytest.mark.parametrize("mode, product, rate", [
    ("empire", "drone", 200), ("infinite", "white_science", 10), ("infinite", "gen5_chip", 10),
])
def test_no_single_swap_makes_the_plan_cheaper(mode, product, rate):
    best = optimizer(mode, power="own", off=["byproducts"])
    weights = GOALS["Least power"]
    order = best.breakdown.products_first(product)
    options = {item: best.producer.Setups(item, last=item == product) for item in order if item not in best.switch.supply}
    priced, raw = best._price(order, options, dict.fromkeys(order, 1.0), weights)
    draft = best._swap(product, rate, order, priced, raw)
    for item, entries in priced.items():
        for entry in entries:
            other = best._settle(product, rate, order, priced, raw, {**draft.picked, item: entry})
            assert other.cost >= draft.cost - 1e-5, item


def test_the_best_parcel_depends_on_the_whole_factory():
    small, large = (OPTIMIZERS["infinite"].plan("white_science", rate).steps for rate in (1, 500))
    assert any(small[item].option != large[item].option for item in small)


def test_supply_limit_moves_the_plan_to_lower_inputs():
    free = OPTIMIZERS["empire"].plan("yellow_science", 20)
    needed = free.supply["copper_ore"].needed
    capped = OPTIMIZERS["empire"].plan("yellow_science", 20, {"copper_ore": needed * 0.9})
    assert capped.is_valid()
    assert capped.supply["copper_ore"].needed <= needed * 0.9 + 1e-6


def test_impossible_supply_is_reported_not_hidden():
    plan = OPTIMIZERS["empire"].plan("gears", 100, {"iron_ore": 1})
    assert [(p.kind, p.resource) for p in plan.problems] == [("supply", "iron_ore")]
    # A Source gives what its rank gives, and there is only one
    plan = optimizer("infinite", tiers={"supply": 0}).plan("gears", 1000)
    assert ("supply", "iron_ore") in [(p.kind, p.resource) for p in plan.problems]


def test_a_hub_only_lets_so_many_items_in():
    # Rocket parts take 10 raw materials, and the product needs a way out too
    plan = optimizer(tiers={"hub_ports": 3}).plan("rocket_parts", 1)
    assert [(p.kind, p.needed, p.available) for p in plan.problems] == [("ports", 11, 10)]
    assert optimizer(tiers={"hub_ports": 4}).plan("rocket_parts", 1).is_valid()


def test_power_is_part_of_the_plan():
    plan = OPTIMIZERS["empire"].plan("drone", 200)
    share = OPTIMIZERS["empire"].switch.energy_multiplier
    assert plan.energy == pytest.approx(share * sum(step.energy for step in plan.steps.values()), rel=1e-3)
    assert plan.power.coal == pytest.approx(plan.energy / 32)  # 0.5 coal makes 16 power
    assert plan.power.parcels * plan.power.buildings * 16 >= plan.energy * 1.05 - 16
    assert plan.parcels == sum(step.parcels for step in plan.steps.values()) + plan.power.parcels


def test_efficiency_makes_the_whole_factory_smaller():
    plain = optimizer(tiers={"energy_efficiency": 0}).plan("drone", 200)
    upgraded = optimizer(tiers={"energy_efficiency": 10}).plan("drone", 200)
    assert upgraded.energy < plain.energy and upgraded.parcels < plain.parcels


def test_solar_and_your_own_power_need_no_coal():
    solar = optimizer("infinite", power="solar").plan("red_science", 50)
    assert solar.power.parcels > 0 and solar.power.coal == 0
    own = optimizer("infinite", power="own").plan("red_science", 50)
    assert own.power.parcels == 0 and own.energy > 0


def test_byproducts_are_used_when_they_are_worth_something():
    plan = OPTIMIZERS["infinite"].plan("yellow_science", 100)
    assert plan.byproducts["sulfur"] > 0 and plan.byproducts["coal_ash"] > 0
    without = optimizer("infinite", off=["byproducts"]).plan("yellow_science", 100)
    assert without.byproducts == {} and "coal_ash" in without.steps


def test_headroom_goes_to_everything_but_the_product():
    plan = optimizer(headroom=0.2).plan("gears", 100)
    assert plan.steps["iron_plates"].output >= plan.steps["iron_plates"].needed * 1.2 - 1e-6
    assert plan.steps["gears"].output < 100 * 1.2


def test_boost_and_at_least_ask_for_more():
    plain, more = (OPTIMIZERS["empire"].plan("gears", 100, boost=boost) for boost in (None, {"iron_plates": 1.5}))
    for plan, boost in ((plain, 1), (more, 1.5)):  # on top of 5% headroom
        plates = plan.steps["iron_plates"]
        assert plates.output >= plates.needed * 1.05 * boost - 1e-6
    assert more.steps["iron_plates"].spare > plain.steps["iron_plates"].spare
    greedy = OPTIMIZERS["empire"].plan("gears", 100, at_least={"iron_plates": 90})
    assert greedy.steps["iron_plates"].needed == 90


def test_weights_change_the_answer():
    cheap = OPTIMIZERS["empire"].plan("gears", 500, weights=Weights(energy=0))
    dear = OPTIMIZERS["empire"].plan("gears", 500, weights=Weights(energy=20))
    assert dear.energy < cheap.energy


def test_steps_offer_other_setups():
    step = OPTIMIZERS["infinite"].plan("gears", 50).steps["gears"]
    kinds = {(option.parcel, option.beacon_type) for option in [step.option, *step.alternatives]}
    assert len(step.alternatives) == 3 and len(kinds) == 4


def test_bad_input_says_why():
    plan = OPTIMIZERS["empire"].plan
    with pytest.raises(NoUsableOption, match="'white_science' needs 'satellite'. 'satellite' can't be built: .*300 copper_plates"):
        plan("white_science", 250)
    with pytest.raises(InvalidInput, match="'coal' is a raw material. A hub brings it in"):
        plan("coal", 10)
    with pytest.raises(NotAvailable, match="needs Improved Electronics"):
        optimizer(research=["Basic Electronics"]).plan("gen2_chip", 1)
    with pytest.raises(RecipeNotFound, match="copper_ore"):
        plan("gears", 1, {"coper_ore": 5})
    with pytest.raises(InvalidInput, match="Rate must be more than 0"):
        plan("gears", 0)
