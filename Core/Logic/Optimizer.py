from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, replace

from Core.Data import (
    ASH_PER_ENERGY, COAL, COAL_ASH, COAL_PER_ENERGY, COAL_PLANT, OWN_POWER, POWER, POWER_SOURCES,
)
from Core.errors import InvalidInput, NoUsableOption, require_number
from Core.Logic.BuildCost import raw_worth, setup_cost, worth_of
from Core.Logic.Nodes import MAX_CONNECTIONS, TOLERANCE, Problem
from Core.Logic.Options import ParcelOption
from Core.Logic.Plan import Plan, Power, Step
from Core.Logic.ProdEng import ProdEng
from Core.Logic.RecipeBreakDown import BreakdownEngine
from Core.Logic.Selector import Selector, Weights
from Core.Logic.SupEng import SupEng, SupplyOption

ENERGY_UNIT = 512.0
RAW_UNIT = 128.0
BUILD_UNIT = 1024.0

# EFFICIENCY_TUNING: What each plan saves on.
GOALS = {
    "Fewest parcels": Weights(parcels=1, energy=0, raw_material=0),
    "Least power": Weights(parcels=0.1, energy=1, raw_material=0),
    "Least raw": Weights(parcels=0.1, energy=0, raw_material=1),
    "Least build cost": Weights(parcels=0.1, energy=0, raw_material=0, build=1),
}
# EFFICIENCY_TUNING: How far from the goal a plan may land, and in how many steps each way it looks.
RATE_BAND = {"Least build cost": 0.05}
BAND_STEPS = 2

MAX_ATTEMPTS = 30
MAX_ROUNDS = 60
MAX_PASSES = 50
ALTERNATIVES = 3


@dataclass(frozen=True)
class Ask:
    needed: float
    able: float


@dataclass(frozen=True)
class Priced:
    option: ParcelOption
    per_parcel: float
    per_item: float
    slots: int
    own_per_item: float
    least_per_item: float
    takes: tuple[tuple[str, float], ...]

    def parcels(self, ask: Ask) -> int:
        return self.option.parcels_for(ask.able)

    def cost(self, ask: Ask) -> float:
        return self.parcels(ask) * self.per_parcel + ask.needed * self.per_item

    def own_cost(self, ask: Ask) -> float:
        return self.parcels(ask) * self.per_parcel + ask.needed * self.own_per_item

    def rank(self, ask: Ask) -> tuple:
        option, parcels = self.option, self.parcels(ask)
        return round(parcels * self.per_parcel + ask.needed * self.per_item, 9), parcels, self.slots, option.buildings + option.beacons


Choice = tuple[Priced, Ask]


@dataclass(frozen=True)
class Case:
    product: str
    rate: float
    order: list[str]
    priced: dict[str, list[Priced]]
    raw_prices: dict[str, float]


@dataclass(frozen=True)
class Draft:
    chosen: dict[str, Choice]
    needs: dict[str, float]
    byproducts_used: dict[str, float]
    byproducts: dict[str, float]
    cost: float

    @property
    def picked(self) -> dict[str, Priced]:
        return {item: entry for item, (entry, _) in self.chosen.items()}


# INFO: Picks the cheapest parcel setup for every item in the factory.
class Optimizer:
    def __init__(self, switch: Selector, weights: Weights | None = None):
        self.switch = switch
        self.weights = weights or switch.weights
        self.breakdown = BreakdownEngine(switch.chain)
        self.producer = ProdEng({"switch": switch})
        self.supplier = SupEng({"switch": switch})
        self.power_parcel = max(switch.parcels.values(), key=lambda parcel: parcel.slots)
        self.boost: dict[str, float] = {}
        self.at_least: dict[str, float] = {}
        sources = POWER_SOURCES[switch.mode.name]
        self.power_source = None if switch.power == OWN_POWER else sources[switch.power]
        self.burns_coal = self.power_source is COAL_PLANT
        self.recipes = switch.chain.production_chain
        self.worth = raw_worth(self.recipes)

    def Projected(
        self, product: str, rate: float, supply_limits: Mapping[str, float] | None = None
    ) -> dict[str, Plan]:
        return {
            goal: self.plan(product, self.best_rate(product, rate, RATE_BAND.get(goal, 0.0), supply_limits, weights),
                            supply_limits, weights)
            for goal, weights in GOALS.items()
        }

    # EFFICIENCY_TUNING: Tries rates a little under and over the target and keeps the cheapest plan.
    def best_rate(
        self, product: str, rate: float, band: float, supply_limits: Mapping[str, float] | None = None,
        weights: Weights | None = None,
    ) -> float:
        if not band:
            return rate
        scored = []
        for step in range(-BAND_STEPS, BAND_STEPS + 1):
            tried = rate * (1 + band * step / BAND_STEPS)
            plan = self.plan(product, tried, supply_limits, weights)
            scored.append((not plan.is_valid(), round(plan.cost, 9), abs(step), tried))
        return min(scored)[3]

    def _build_worth(self, option: ParcelOption) -> float:
        return worth_of(setup_cost(option, self.recipes, self.switch.beacon_tier, self.switch.parcels[option.parcel].cost), self.worth)

    def plan(
        self, product: str, rate: float, supply_limits: Mapping[str, float] | None = None,
        weights: Weights | None = None, boost: Mapping[str, float] | None = None,
        at_least: Mapping[str, float] | None = None,
    ) -> Plan:
        rate = require_number("Rate", rate, above=0)
        weights = weights or self.weights
        self.boost = {name: require_number(f"Boost of '{name}'", size, minimum=1) for name, size in (boost or {}).items()}
        self.at_least = {name: require_number(f"Rate of '{name}'", least, minimum=0) for name, least in (at_least or {}).items()}
        self.switch.require(product)
        if product in self.switch.supply:
            raise InvalidInput(f"'{product}' is a raw material. A {self.supplier.kind} brings it in, there is nothing to build.")

        order = self.breakdown.products_first(product)
        if self.burns_coal:
            order = [item for item in order if item != COAL] + [COAL]
        caps = self._caps(order, supply_limits or {})
        linked = self._with_byproducts(order)
        options = {}
        for item in order:
            if item in self.switch.supply:
                continue
            try:
                options[item] = self.producer.Setups(item, last=item == product, byproducts=item in linked)
            except NoUsableOption as error:
                raise error if item == product else NoUsableOption(f"'{product}' needs '{item}'. {error}") from None
        scarcity = dict.fromkeys(order, 1.0)

        plans: list[Plan] = []
        for _ in range(MAX_ATTEMPTS):
            plan = self._build(product, rate, order, options, caps, scarcity, weights)
            if plan.is_valid():
                return plan
            plans.append(plan)
            over = [problem.resource for problem in plan.problems if problem.resource is not None]
            if not over:
                break
            for item in over:
                scarcity[item] *= 2
        return min(plans, key=lambda p: (max(x.severity for x in p.problems), p.cost))

    def _caps(self, order: list[str], limits: Mapping[str, float]) -> dict[str, float]:
        caps = {}
        for item, cap in limits.items():
            self.switch.chain.get_recipe(item)
            caps[item] = require_number(f"Supply limit for '{item}'", cap, minimum=0)
        for item in order:
            if item in self.switch.supply:
                caps[item] = min(caps.get(item, math.inf), self.supplier.Most(item))
        return {item: cap for item, cap in caps.items() if cap < math.inf}

    def _with_byproducts(self, order: list[str]) -> set[str]:
        if not self.switch.will("byproducts"):
            return set()
        return {
            item for item in order
            if item not in self.switch.supply
            and any(name in order for name in self.switch.chain.get_recipe(item).get("Byproduct", {}))
        }

    # CALC_MATH: What every setup costs in parcels, power and raw material.
    def _price(
        self, product: str, rate: float, order: list[str], options: dict[str, list[ParcelOption]],
        scarcity: dict[str, float], weights: Weights,
    ) -> Case:
        per_parcel = max(weights.parcels, weights.tie_break)
        per_raw = max(weights.raw_material, weights.tie_break) / RAW_UNIT
        per_energy = max(weights.energy, weights.tie_break) / ENERGY_UNIT
        if self.power_source is not None:
            per_energy += per_parcel / self.power_source.parcel_energy(self.power_parcel)
        if self.burns_coal:
            per_energy += COAL_PER_ENERGY * per_raw * scarcity[COAL] * weights.fuel
        per_build = weights.build / BUILD_UNIT
        if per_build and self.power_source is not None:
            generator = worth_of(self.power_source.cost, self.worth) / self.power_source.energy
            per_energy += per_build * (generator + worth_of(self.power_parcel.cost, self.worth) / self.power_source.parcel_energy(self.power_parcel))
        per_energy *= self.switch.energy_multiplier

        prices: dict[str, float] = {}
        lowest: dict[str, float] = {}
        priced: dict[str, list[Priced]] = {}
        for item in reversed(order):
            if item in self.switch.supply:
                prices[item] = lowest[item] = per_raw * scarcity[item]
                continue
            priced[item] = []
            for option in options[item]:
                takes = tuple((name, qty / option.output) for name, qty in option.inputs.items())
                own = scarcity[item] / option.output * (option.energy - option.idle) * per_energy
                priced[item].append(Priced(
                    option,
                    scarcity[item] * (per_parcel * (1 + option.connections / (MAX_CONNECTIONS - 2)) + option.idle * per_energy)
                    + (per_build * self._build_worth(option) if per_build else 0.0),
                    own + scarcity[item] * sum(qty * prices[name] for name, qty in takes),
                    self.switch.parcels[option.parcel].slots,
                    own,
                    own + sum(qty * lowest[name] for name, qty in takes),
                    takes,
                ))
            prices[item] = min(entry.per_parcel / entry.option.output + entry.per_item for entry in priced[item])
            lowest[item] = min(entry.least_per_item for entry in priced[item])
        return Case(product, rate, order, priced, {item: prices[item] for item in order if item in self.switch.supply})

    def _build(
        self, product: str, rate: float, order: list[str], options: dict[str, list[ParcelOption]],
        caps: dict[str, float], scarcity: dict[str, float], weights: Weights,
    ) -> Plan:
        case = self._price(product, rate, order, options, scarcity, weights)
        draft = self._swap(case)
        chosen, needs = draft.chosen, draft.needs

        steps = {}
        for item, (entry, ask) in chosen.items():
            parcels = entry.parcels(ask)
            option = self.producer.Trim(entry.option, ask.able / parcels, last=item == product)
            steps[item] = Step(item, option, ask.needed, parcels, entry.cost(ask), self._alternatives(case.priced[item], entry, ask))

        energy = self._energy(chosen)
        supply = {}
        for item in order:
            if item in self.switch.supply and needs[item] > TOLERANCE:
                enough = min(needs[item] * self._headroom(item), self.supplier.Most(item))
                supply[item] = replace(self.supplier.Best(item, enough), needed=needs[item])

        power = self._power(energy)
        cost = weights.parcels * (sum(step.parcels for step in steps.values()) + power.parcels)
        cost += weights.energy * energy / ENERGY_UNIT
        cost += weights.raw_material * sum(option.needed for option in supply.values()) / RAW_UNIT
        if weights.build:
            built = sum(step.parcels * self._build_worth(step.option) for step in steps.values())
            if self.power_source is not None:
                built += power.parcels * (power.buildings * worth_of(self.power_source.cost, self.worth) + worth_of(self.power_parcel.cost, self.worth))
            cost += weights.build * built / BUILD_UNIT
        return Plan(product, rate, steps, supply, draft.byproducts_used, power, cost, self._problems(needs, caps, supply))

    # EFFICIENCY_TUNING: Swaps setups like a bubble sort until the factory stops getting cheaper.
    def _swap(self, case: Case) -> Draft:
        best = self._settle(case)
        for _ in range(MAX_PASSES):
            picked = self._one_pass(case, best)
            if picked == best.picked:
                break
            draft = self._settle(case, picked)
            if draft.cost >= best.cost - TOLERANCE:
                break
            best = draft
        return best

    # EFFICIENCY_TUNING: Goes past every item once and skips the setups that can't win, like a quick sort.
    def _one_pass(self, case: Case, draft: Draft) -> dict[str, Priced]:
        picked = draft.picked
        made = [item for item in case.order if item in picked]
        needs: defaultdict[str, float] = defaultdict(float, {case.product: case.rate})
        spent = 0.0

        # EFFICIENCY_TUNING: Works like _ask and own_cost, but reads what stays the same for an item once, as this runs for every setup tried.
        rooms = {item: self._room(item, case.product) for item in made}
        fixed = {item: (room, draft.byproducts.get(item, 0.0) / room, self.at_least.get(item, 0.0)) for item, room in rooms.items()}

        def add(item: str, entry: Priced, needs: defaultdict[str, float]) -> float:
            room, on_the_side, least = fixed[item]
            need = needs[item]
            if need < least:
                need = least
            needed = need - on_the_side if on_the_side < need else 0.0
            if needed <= TOLERANCE:
                return 0.0
            for name, qty in entry.takes:
                needs[name] += qty * needed
            return max(1, math.ceil(needed * room / entry.option.output - TOLERANCE)) * entry.per_parcel + needed * entry.own_per_item

        def whole_factory(number: int, needs: defaultdict[str, float], cost: float, limit: float) -> float:
            for item in made[number:]:
                cost += add(item, picked[item], needs)
                if cost >= limit:
                    return cost
            return cost + sum(needs[item] * price for item, price in case.raw_prices.items())

        for number, item in enumerate(made):
            ask = self._ask(item, case.product, needs[item], draft.byproducts)
            if ask.needed > TOLERANCE:
                without = whole_factory(number + 1, needs.copy(), spent, math.inf)
                trial = needs.copy()
                lowest = whole_factory(number + 1, trial, spent + add(item, picked[item], trial), math.inf)
                tries = sorted(
                    (without + entry.parcels(ask) * entry.per_parcel + ask.needed * entry.least_per_item, place)
                    for place, entry in enumerate(case.priced[item])
                )
                for at_best, place in tries:
                    if at_best >= lowest - TOLERANCE:
                        break
                    entry = case.priced[item][place]
                    trial = needs.copy()
                    cost = whole_factory(number + 1, trial, spent + add(item, entry, trial), lowest)
                    if cost < lowest - TOLERANCE:
                        lowest, picked[item] = cost, entry
            spent += add(item, picked[item], needs)
        return picked

    # SPECIAL_CASE: Replans until the byproducts it counts on match the ones it makes.
    def _settle(self, case: Case, picked: Mapping[str, Priced] | None = None) -> Draft:
        counted_on: dict[str, float] = {}
        lowest: dict[str, float] = {}
        for round_ in range(MAX_ROUNDS + 1):
            if round_ == MAX_ROUNDS:
                counted_on = lowest
            chosen, needs, used = self._choose_all(case, counted_on, picked or {})
            made = self._byproducts(chosen)
            if round_ == MAX_ROUNDS or all(abs(made[item] - counted_on.get(item, 0.0)) < TOLERANCE for item in made):
                break
            if round_ >= MAX_ROUNDS // 2:
                lowest = {item: min(amount, lowest.get(item, amount)) for item, amount in made.items()}
            counted_on = made

        burnt = self._energy(chosen) * COAL_PER_ENERGY if self.burns_coal else 0.0
        unburnt = {**needs, COAL: needs[COAL] - burnt}
        cost = sum(unburnt[item] * price for item, price in case.raw_prices.items())
        for entry, ask in chosen.values():
            cost += entry.own_cost(ask)
        return Draft(chosen, needs, used, counted_on, cost)

    def _choose_all(
        self, case: Case, byproducts: Mapping[str, float], picked: Mapping[str, Priced]
    ) -> tuple[dict[str, Choice], dict[str, float], dict[str, float]]:
        needs: defaultdict[str, float] = defaultdict(float, {case.product: case.rate})
        chosen: dict[str, Choice] = {}
        used: dict[str, float] = {}
        for item in case.order:
            if item in self.switch.supply:
                continue
            ask = self._ask(item, case.product, needs[item], byproducts)
            needs[item] = max(needs[item], self.at_least.get(item, 0.0))
            used[item] = needs[item] - ask.needed
            if ask.needed <= TOLERANCE:
                continue
            entry = picked.get(item) or min(case.priced[item], key=lambda candidate: candidate.rank(ask))
            chosen[item] = entry, ask
            for name, qty in entry.option.inputs.items():
                needs[name] += qty * ask.needed / entry.option.output
        if self.burns_coal:
            needs[COAL] += self._energy(chosen) * COAL_PER_ENERGY
        return chosen, needs, {item: amount for item, amount in used.items() if amount > TOLERANCE}

    def _ask(self, item: str, product: str, need: float, byproducts: Mapping[str, float]) -> Ask:
        room = self._room(item, product)
        need = max(need, self.at_least.get(item, 0.0))
        needed = need - min(byproducts.get(item, 0.0) / room, need)
        return Ask(needed, needed * room)

    def _room(self, item: str, product: str) -> float:
        return self.boost.get(item, 1.0) if item == product else self._headroom(item)

    def _headroom(self, name: str) -> float:
        return (1 + self.switch.headroom) * self.boost.get(name, 1.0)

    def _byproducts(self, chosen: Mapping[str, Choice]) -> dict[str, float]:
        made: defaultdict[str, float] = defaultdict(float)
        for entry, ask in chosen.values():
            for name, qty in entry.option.byproducts.items():
                made[name] += qty * ask.needed / entry.option.output
        if self.burns_coal and self.switch.will("byproducts"):
            made[COAL_ASH] += self._energy(chosen) * ASH_PER_ENERGY
        return made

    def _energy(self, chosen: Mapping[str, Choice]) -> float:
        total = 0.0
        for entry, ask in chosen.values():
            option = entry.option
            total += entry.parcels(ask) * option.idle + (option.energy - option.idle) * ask.needed / option.output
        return total * self.switch.energy_multiplier

    def _power(self, energy: float) -> Power:
        if self.power_source is None or energy <= TOLERANCE:
            return Power(self.switch.power, energy)
        buildings = math.ceil(energy * self._headroom(POWER) / self.power_source.energy - TOLERANCE)
        parcels = math.ceil(buildings / self.power_parcel.slots)
        per_parcel = math.ceil(buildings / parcels)
        return Power(
            self.switch.power, energy, parcels, per_parcel, self.power_parcel.name,
            makes=parcels * per_parcel * self.power_source.energy,
            coal=energy * COAL_PER_ENERGY if self.burns_coal else 0.0,
            coal_ash=energy * ASH_PER_ENERGY if self.burns_coal else 0.0,
        )

    def _alternatives(self, priced: list[Priced], chosen: Priced, ask: Ask) -> list[ParcelOption]:
        best: dict[tuple, Priced] = {}
        for entry in priced:
            kind = entry.option.parcel, entry.option.beacon_type
            if kind not in best or entry.rank(ask) < best[kind].rank(ask):
                best[kind] = entry
        best.pop((chosen.option.parcel, chosen.option.beacon_type), None)
        ranked = sorted(best.values(), key=lambda entry: entry.rank(ask))
        return [entry.option for entry in ranked[:ALTERNATIVES]]

    def _problems(self, needs: Mapping[str, float], caps: Mapping[str, float], supply: Mapping[str, SupplyOption]) -> list[Problem]:
        copies = self.switch.copies
        problems = [
            Problem(
                "supply", f"Needs {needs[item] * copies:,.10g} {item}, but only {cap * copies:,.10g} is available.",
                needs[item], cap, item,
            )
            for item, cap in caps.items()
            if item in needs and needs[item] > cap + TOLERANCE
        ]
        ports = self.switch.ports
        if ports is not None and len(supply) + 1 > ports:
            problems.append(Problem(
                "ports",
                f"It takes {len(supply)} raw materials in and the product out, but a production hub has {ports} "
                f"input/output parcels. Make part of it in another hub.",
                len(supply) + 1, ports,
            ))
        return sorted(problems, key=lambda p: p.severity, reverse=True)
