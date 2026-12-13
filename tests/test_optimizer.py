import itertools

import pytest

from Core.Data import Production_Chain
from Core.Data.recipes import ingredients_of
from Core.errors import InvalidInput, NoUsableOption, RecipeNotFound
from Core.Logic.Nodes import NodeLimits
from Core.Logic.Optimizer import Optimizer, ParcelOption, Weights

LIMITS = NodeLimits(edge_throughput=32, node_multiplier=12)
CHAIN = Production_Chain()
BEACONS = {"Speed": (0.08, 0.08), "Productivity": (0.04, 0.0)}


def setups(slots):
    yield slots, 0, None
    for beacons in range(1, slots):
        for kind in BEACONS:
            yield slots - beacons, beacons, kind


def connections(table, used):
    return next(count for top, count in table if used <= top)


def extract(item, yield_=0.5, tier=4.5):
    for buildings, beacons, kind in setups(16):
        production, consumption = BEACONS.get(kind, (0, 0))
        base = buildings * (1 if item == "oxygen" else yield_)
        yield ParcelOption(
            item, buildings, base * (1 + production * beacons) * tier, 1, {}, beacons, kind,
            energy=8 * buildings + 24 * beacons, mined=base * (1 + consumption * beacons),
        )


def produce(item):
    recipe = CHAIN.get_recipe(item)
    for slots in (2, 8, 14, 20, 26, 32):
        for buildings, beacons, kind in setups(slots):
            production, consumption = BEACONS.get(kind, (0, 0))
            yield ParcelOption(
                item, buildings, buildings * recipe["output"] * (1 + production * beacons),
                connections([(2, 8), (8, 7), (14, 6), (20, 5), (26, 4), (32, 3)], slots),
                {i: q * buildings * (1 + consumption * beacons) for i, q in ingredients_of(recipe).items()},
                beacons, kind, energy=8 * buildings + 24 * beacons,
            )


def optimizer(**changes):
    return Optimizer(**{
        "production_chain": CHAIN, "extract": extract, "produce": produce, "limits": LIMITS, **changes,
    })


def fixed(**options):
    return lambda item: options[item]


@pytest.mark.parametrize("product, rate", [("gears", 3), ("yellow_science", 10), ("white_science", 5)])
def test_every_step_covers_what_the_chain_takes(product, rate):
    plan = optimizer().plan(product, rate)
    assert plan.is_valid()
    used = dict.fromkeys(plan.steps, 0.0)
    used[product] = rate
    used["coal"] = plan.power.coal
    for step in plan.steps.values():
        assert step.spare >= -1e-3
        assert step.option.connections(LIMITS) <= step.option.max_connections
        for item, qty in step.option.inputs.items():
            used[item] += qty * step.needed / step.option.output
    assert {i: s.needed for i, s in plan.steps.items()} == pytest.approx(used)


def test_split_depends_on_the_whole_factory():
    small = optimizer().plan("white_science", 1).steps
    large = optimizer().plan("white_science", 20).steps
    assert any(small[item].option != large[item].option for item in small)


def test_expensive_inputs_beat_a_faster_parcel():
    fast = ParcelOption("bricks", 20, 40, 5, {"stone": 160, "coal": 8}, 12, "Speed")
    lean = ParcelOption("bricks", 20, 30, 5, {"stone": 45, "coal": 4}, 12, "Productivity")
    sources = {
        "extract": fixed(
            stone=[ParcelOption("stone", 16, 10, 1)], coal=[ParcelOption("coal", 16, 10, 1)],
        ),
        "produce": fixed(bricks=[fast, lean]),
    }
    assert optimizer(**sources).plan("bricks", 120).steps["bricks"].option is lean

    sources["extract"] = fixed(
        stone=[ParcelOption("stone", 16, 1e6, 1)], coal=[ParcelOption("coal", 16, 1e6, 1)],
    )
    assert optimizer(**sources).plan("bricks", 120).steps["bricks"].option is fast


def test_supply_limit_moves_the_plan_to_lower_inputs():
    free = optimizer().plan("yellow_science", 20)
    needed = free.steps["copper_ore"].needed
    capped = optimizer().plan("yellow_science", 20, {"copper_ore": needed * 0.8})
    assert capped.is_valid()
    assert capped.steps["copper_ore"].needed <= needed * 0.8 + 1e-6
    assert capped.cost >= free.cost


def test_impossible_supply_is_reported_not_hidden():
    plan = optimizer().plan("gears", 100, {"iron_ore": 1})
    assert not plan.is_valid()
    assert [(p.kind, p.resource) for p in plan.problems] == [("supply", "iron_ore")]


def test_close_to_the_true_best_of_every_combination():
    def few(source):
        return lambda item: list(source(item))[::9]

    best = optimizer(extract=few(extract), produce=few(produce))
    for rate in (1, 10, 60):
        plan = best.plan("bricks", rate)
        choices = {i: best.usable_options(i) for i in plan.steps}
        choices["coal"] = best._self_powered(choices["coal"])
        order = list(plan.steps)
        true_best = min(
            best._build(order, {i: [o] for i, o in zip(order, combo)}, rate, {}, dict.fromkeys(order, 1.0)).cost
            for combo in itertools.product(*(choices[i] for i in order))
        )
        assert true_best <= plan.cost + 1e-9
        assert plan.cost <= true_best * 1.1


def test_weights_change_the_answer():
    cheap_power = optimizer(weights=Weights(energy=0)).plan("gears", 500)
    dear_power = optimizer(weights=Weights(energy=20)).plan("gears", 500)
    assert dear_power.energy < cheap_power.energy
    assert dear_power.parcels > cheap_power.parcels


def test_steps_offer_other_setups():
    step = optimizer().plan("gears", 50).steps["gears"]
    assert len(step.alternatives) == 3 and step.option not in step.alternatives


def test_bad_options_are_named():
    crowded = ParcelOption("gears", 32, 64, 1, {"iron_plates": 32})
    with pytest.raises(NoUsableOption, match="'gears'"):
        optimizer(produce=lambda item: [crowded]).plan("gears", 1)
    with pytest.raises(InvalidInput, match="Option for 'steel' is for 'gears'"):
        optimizer(produce=lambda item: [crowded]).plan("steel", 1)
    with pytest.raises(InvalidInput, match="Output of 'gears'"):
        ParcelOption("gears", 0, 0, 3)
    with pytest.raises(RecipeNotFound, match="copper_ore"):
        optimizer().plan("gears", 1, {"coper_ore": 5})
