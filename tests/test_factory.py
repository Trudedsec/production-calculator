import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from Core.errors import InvalidInput, NoUsableOption, UnknownOption
from Core.Logic.Factory import Factory
from Core.Logic.FactorySim import FactorySim
from Core.Logic.Layout import Layout
from Core.Logic.Optimizer import GOALS, RATE_BAND, Optimizer
from Core.Logic.Options import ParcelOption
from Core.Logic.Selector import Selector
from Core.Logic.SupEng import SupplyOption
from Core.Logic.Tick import Wire

GAME_RUNS = json.loads((Path(__file__).parent / "game_runs.json").read_text(encoding="utf-8"))
FACTORIES = {mode: Factory(Selector(mode)) for mode in ("empire", "infinite")}
SCIENCE = ["red_science", "green_science", "blue_science", "purple_science", "yellow_science"]


def rebuild(saved):
    power = saved["power"]
    return SimpleNamespace(
        switch=Selector(saved["mode"], **saved["how"]),
        exit=saved["exit"],
        parcels={
            name: ParcelOption(recipe, makers, 1, 8, beacons=beacons, beacon_type=kind, parcel=parcel)
            for name, (recipe, parcel, makers, beacons, kind) in saved["parcels"].items()
        },
        power=power["parcels"],
        supply={name: SupplyOption(item, "", 0, count, rate, rate) for name, (item, rate, count) in saved["supply"].items()},
        wires=[Wire(*wire) for wire in saved["wires"]],
        plan=SimpleNamespace(
            product=saved["product"], power=SimpleNamespace(**power),
            steps=dict.fromkeys(recipe for recipe, *_ in saved["parcels"].values()),
        ),
    )


@pytest.mark.parametrize("saved", GAME_RUNS, ids=lambda saved: f"{saved['mode']} {saved['product']}")
def test_the_simulator_does_what_the_game_does(saved):
    sim = FactorySim(rebuild(saved))
    assert [sim.Tick() for _ in saved["game"]["out"]] == pytest.approx(saved["game"]["out"], abs=1e-6)
    for name, stock in saved["game"]["stocks"].items():
        assert {item: sim.stocks[name].get(item, 0.0) for item in stock} == pytest.approx(stock, abs=1e-6)


@pytest.mark.parametrize("mode", FACTORIES)
def test_200_drones(mode):
    plans = FACTORIES[mode].Projected()
    assert list(plans) == list(GOALS)
    for goal, blueprint in plans.items():
        assert blueprint.works and blueprint.run.output >= 199 * (1 - RATE_BAND.get(goal, 0.0))
        assert blueprint.layout.problems() == []
        assert blueprint.run.power_share > 0.99


@pytest.mark.parametrize("mode, product, rate", [
    ("empire", "drone", 200), ("empire", "oxygen", 200), ("infinite", "gen4_chip", 10), ("infinite", "hg_copper_ore", 200),
])
def test_every_plan_is_the_best_at_its_own_goal(mode, product, rate):
    plans = FACTORIES[mode].Projected(product, rate)
    for goal, score in Factory.BEST_AT.items():
        allowed = [blueprint for blueprint in plans.values() if blueprint.plan.rate >= rate * (1 - RATE_BAND.get(goal, 0.0)) - 1e-9]
        assert plans[goal].works
        assert score(plans[goal]) == min(score(blueprint) for blueprint in allowed), goal


def test_build_cost_plan_stays_within_its_band():
    plans = FACTORIES["infinite"].Projected("gen2_chip", 20)
    plan = plans["Least build cost"].plan
    assert 20 * (1 - RATE_BAND["Least build cost"]) - 1e-9 <= plan.rate <= 20 * (1 + RATE_BAND["Least build cost"]) + 1e-9
    for goal in GOALS:
        if goal not in RATE_BAND:
            assert plans[goal].plan.rate == 20


def test_it_says_when_two_goals_have_the_same_plan():
    plans = FACTORIES["infinite"].Projected("hg_copper_ore", 200)
    assert plans["Fewest parcels"] is plans["Least power"]
    assert Factory.Same(plans) == ["Fewest parcels and Least power are the same plan here: it's the best at both."]
    assert Factory.Same({"a": plans["Least raw"], "b": plans["Least power"]}) == []
    assert Factory.Same(dict.fromkeys("abc", plans["Least raw"])) == ["One plan is the best at everything here."]
    three = {"a": plans["Least raw"], "b": plans["Least raw"], "c": plans["Least raw"], "d": plans["Least power"]}
    assert Factory.Same(three) == ["a, b and c are the same plan here: it's the best at all of them."]


@pytest.mark.parametrize("mode, product", [(mode, product) for mode in FACTORIES for product in SCIENCE] + [("infinite", "white_science")])
def test_every_science_pack_at_200(mode, product):
    blueprint = FACTORIES[mode].Build(product, 200, GOALS["Fewest parcels"])
    assert blueprint.works and blueprint.run.share < 1.15


def test_the_same_factory_is_simulated_once(monkeypatch):
    runs = []
    run = FactorySim.Run
    monkeypatch.setattr(FactorySim, "Run", lambda sim, ticks=None: runs.append(sim.layout.plan) or run(sim, ticks))
    plans = Factory(Selector()).Projected("drone", 200)
    assert not any(plan.same_factory(other) for place, plan in enumerate(runs) for other in runs[:place])
    assert [note for note in plans["Least build cost"].notes if "of the goal" in note] == list(plans["Least build cost"].remarks)


def test_links_show_what_they_must_carry_when_the_game_takes_nothing():
    built = Factory(Selector("infinite")).Build("petroleum_barrel", 100)
    wires = [wire for wire in built.layout.wires if wire.item == "oil_barrel"]
    into = sum(flow for wire, flow in zip(wires, built.flows["oil_barrel"]) if wire.target in built.layout.parcels)
    assert sum(built.run.flows["oil_barrel"]) == 0
    step = built.plan.steps["petroleum_barrel"]
    assert into == pytest.approx(step.option.inputs["oil_barrel"] * step.parcels * min(1, built.run.steps["petroleum_barrel"].uptime))
    assert all(flow <= wire.limit + 1e-6 for wire, flow in zip(wires, built.flows["oil_barrel"]))
    assert built.raw["oil_barrel"] == pytest.approx(built.plan.supply["oil_barrel"].needed)


def test_too_big_to_simulate():
    with pytest.raises(InvalidInput, match="1,000,000 'drone' per tick takes .* parcels, and more than 5,000"):
        FACTORIES["empire"].Build("drone", 1_000_000)


def test_white_science_needs_infinite():
    with pytest.raises(NoUsableOption, match="'white_science' needs 'satellite'"):
        FACTORIES["empire"].Build("white_science", 200)


def layout(product="gears", rate=200.0, parcels=None):
    switch = Selector("empire")
    plan = Optimizer(switch).plan(product, rate)
    for item, count in (parcels or {}).items():
        plan.steps[item] = replace(plan.steps[item], parcels=count)
    return Layout(plan, switch)


def test_a_small_hub_is_found():
    factory = layout()
    option = factory.supply["iron_ore hub output"]
    factory.supply["iron_ore hub output"] = replace(option, rate=option.needed / 2)
    factory.plan.supply["iron_ore"] = factory.supply["iron_ore hub output"]
    run = FactorySim(factory).Run()
    assert run.share == pytest.approx(0.5, rel=0.02)
    assert run.held_back_by == ["iron_ore"]


def test_too_few_makers_are_found():
    assert layout().plan.steps["iron_plates"].parcels == 3
    run = FactorySim(layout(parcels={"iron_plates": 2})).Run()
    assert run.share < 0.8 and run.held_back_by == ["iron_plates"]


def test_the_trail_leads_to_the_start_of_the_chain():
    plan = layout("drone", 200).plan
    run = FactorySim(layout("drone", 200, {"silicon": plan.steps["silicon"].parcels - 1})).Run()
    assert not run.reached and run.held_back_by == ["silicon"]


def test_too_little_power_is_found():
    factory = layout("drone", 20)
    factory.power = {name: 10 for name in factory.power}
    run = FactorySim(factory).Run()
    assert not run.reached and run.held_back_by == ["power"]
    assert run.power_share < 0.9


@pytest.mark.parametrize("product", ["gears", "drone"])
def test_the_simulation_stops_once_it_makes_what_the_math_says(product):
    built = layout(product)
    run = FactorySim(built).Run()
    assert run.ticks < FactorySim.LONGEST
    assert run.output == pytest.approx(built.plan.estimate, rel=FactorySim.AT_ESTIMATE)
    assert FactorySim(built).Run(16000).output == pytest.approx(run.output, rel=FactorySim.AT_ESTIMATE)


def test_the_math_takes_the_tightest_parcels_or_raw_material():
    plan = layout("drone").plan
    shares = [step.output / step.needed for step in plan.steps.values()]
    shares += [option.rate / option.needed for option in plan.supply.values()]
    assert plan.estimate == pytest.approx(plan.rate * min(shares))
    assert plan.estimate >= plan.rate


def test_falling_short_leads_to_another_try():
    tight = Factory(Selector("infinite", headroom=0))
    first = FactorySim(Layout(tight.optimizer.plan("gen4_chip", 200, weights=GOALS["Least power"]), tight.switch)).Run()
    assert not first.reached
    assert tight.Build("gen4_chip", 200, GOALS["Least power"]).run.share > first.share


def test_a_fixed_number_of_ticks():
    run = FactorySim(layout()).Run(100)
    assert (run.ticks, len(run.history)) == (100, 100)
    assert run.first_output == 3


def test_tables():
    blueprint = FACTORIES["infinite"].Build("yellow_science", 100)
    parcels = blueprint.Parcels().set_index("Item")
    assert list(parcels.index) == [*blueprint.plan.steps, "coal power"]
    assert parcels["Parcels"].sum() == len(blueprint.layout.parcels) + len(blueprint.layout.power)
    assert set(blueprint.Supply()["Raw material"]) == set(blueprint.plan.supply)

    nodes = blueprint.Nodes().set_index("Item")
    assert nodes.loc["yellow_science", "To"] == "warehouse"
    assert nodes.loc["coal", "From"] == "coal source" and "coal power" in nodes.loc["coal", "To"]
    assert len(blueprint.Links()) == len(blueprint.layout.wires)
    assert set(blueprint.Links("gen3_chip")["Item"]) == {"gen3_chip"}


def test_looking_closer_shows_the_other_ways():
    blueprint = FACTORIES["empire"].Build("gears", 100)
    ways = blueprint.Options("iron_plates")
    assert list(ways.iloc[:, 0])[:2] == ["in this plan", "instead"]
    hubs = blueprint.Options("iron_ore")
    assert list(hubs.iloc[:, 0]).count("in this plan") == 1 and hubs["How many"].is_monotonic_decreasing
    with pytest.raises(UnknownOption, match="Did you mean 'iron_plates'"):
        blueprint.Options("iron_plate")


def test_compare():
    plans = {"one": FACTORIES["empire"].Build("gears", 10)}
    table = Factory.Compare(plans)
    assert table.loc["Works", "one"] == "yes"
    assert table.loc["All together", "one"] == plans["one"].layout.total_parcels
