from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, replace

from Core.Data.power import COAL_PLANT, POWER_SOURCES
from Core.errors import InvalidInput, NoUsableOption, require_number
from Core.Logic.Nodes import MAX_CONNECTIONS, TOLERANCE, Problem
from Core.Logic.Options import ParcelOption
from Core.Logic.ProdEng import ProdEng
from Core.Logic.RecipeBreakDown import BreakdownEngine
from Core.Logic.Selector import OWN_POWER, Selector, Weights
from Core.Logic.SupEng import SupEng, SupplyOption

COAL = "coal"
COAL_ASH = "coal_ash"
POWER = "power"  # its name in boost and held_back_by, next to the items
COAL_PER_ENERGY = COAL_PLANT.inputs[COAL] / COAL_PLANT.energy
ASH_PER_ENERGY = COAL_PLANT.outputs[COAL_ASH] / COAL_PLANT.energy

# What the weights compare: one parcel costs as much as this much power or raw material
ENERGY_UNIT = 512.0  # 32 coal plants
RAW_UNIT = 128.0     # what a level 10 hub brings in
TIE_BREAK = 0.01     # the least a weight counts for, so equal plans still get the cheaper one

# The 3 projected plans. Power plants count as parcels in all of them.
GOALS = {
    "Fewest parcels": Weights(parcels=1, energy=0, raw_material=0),
    "Least power": Weights(parcels=0.1, energy=1, raw_material=0),
    "Least raw": Weights(parcels=0.1, energy=0, raw_material=1),
}

MAX_ATTEMPTS = 30
MAX_ROUNDS = 60  # for byproducts, see _settle
MAX_PASSES = 50  # for swapping setups, see _swap. It takes about 5.
ALTERNATIVES = 3


@dataclass(frozen=True)
class Step:
    """One item the factory makes, and the parcels that make it. Rates are per tick."""
    item: str
    option: ParcelOption
    needed: float
    parcels: int
    cost: float
    alternatives: list[ParcelOption]

    @property
    def output(self) -> float:
        return self.parcels * self.option.output

    @property
    def spare(self) -> float:
        return self.output - self.needed

    @property
    def uptime(self) -> float:
        """How much of the time the parcels have to work, 0 to 1."""
        return self.needed / self.output

    @property
    def energy(self) -> float:
        """At the rate the plan needs, before the energy efficiency upgrade."""
        return self.parcels * (self.option.idle + (self.option.energy - self.option.idle) * self.uptime)


@dataclass(frozen=True)
class Power:
    """What the factory runs on. The coal is already part of the plan's supply."""
    source: str           # "coal" | "solar" | "own"
    energy: float         # per tick, after the energy efficiency upgrade
    parcels: int = 0
    buildings: int = 0    # coal plants or solar arrays in each parcel
    parcel: str = ""
    coal: float = 0.0
    coal_ash: float = 0.0


@dataclass(frozen=True)
class Plan:
    """What to build for `rate` of `product` per tick."""
    product: str
    rate: float
    steps: dict[str, Step]            # everything made in parcels, the product first
    supply: dict[str, SupplyOption]   # everything a hub or Source brings in
    byproducts: dict[str, float]      # made on the side and used, so no parcels needed for it
    power: Power
    cost: float
    problems: list[Problem]

    @property
    def energy(self) -> float:
        return self.power.energy

    @property
    def parcels(self) -> int:
        """Without the nodes. The Layout knows how many of those it takes."""
        return sum(step.parcels for step in self.steps.values()) + self.power.parcels

    @property
    def raw(self) -> float:
        return sum(option.needed for option in self.supply.values())

    def is_valid(self) -> bool:
        return not self.problems


@dataclass(frozen=True)
class Ask:
    """What the parcels of one item have to make."""
    needed: float  # per tick, once everything runs
    able: float    # what they should be able to make, so with the headroom


@dataclass(frozen=True)
class Priced:
    """A setup with what it costs, split so any amount is quick to work out."""
    option: ParcelOption
    fixed: float  # every parcel, running or not
    unit: float   # every item it makes, with ingredients out of parcels that are always full
    size: int     # slots in the parcel
    own: float    # every item it makes, without the ingredients
    least: float  # every item it makes, when the ingredients' parcels are already there
    takes: tuple[tuple[str, float], ...]  # ingredients for one

    def parcels(self, ask: Ask) -> int:
        return max(1, math.ceil(ask.able / self.option.output - TOLERANCE))

    def cost(self, ask: Ask) -> float:
        return self.parcels(ask) * self.fixed + ask.needed * self.unit

    def rank(self, ask: Ask) -> tuple:
        option = self.option
        return round(self.cost(ask), 9), self.parcels(ask), self.size, option.buildings + option.beacons


Choice = tuple[Priced, Ask]


@dataclass(frozen=True)
class Draft:
    """A setup for every item, with what the whole factory then costs."""
    chosen: dict[str, Choice]
    needs: dict[str, float]
    used: dict[str, float]  # what comes on the side and gets used
    free: dict[str, float]  # what comes on the side
    cost: float

    @property
    def picked(self) -> dict[str, Priced]:
        return {item: entry for item, (entry, _) in self.chosen.items()}


class Optimizer:
    """Picks a setup for every item. The switch says what it may use."""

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

    def Projected(
        self, product: str, rate: float, supply_limits: Mapping[str, float] | None = None
    ) -> dict[str, Plan]:
        """3 ways to build it, each saving on something else."""
        return {goal: self.plan(product, rate, supply_limits, weights) for goal, weights in GOALS.items()}

    def plan(
        self, product: str, rate: float, supply_limits: Mapping[str, float] | None = None,
        weights: Weights | None = None, boost: Mapping[str, float] | None = None,
        at_least: Mapping[str, float] | None = None,
    ) -> Plan:
        """Cheapest plan found for `rate` of `product` per tick.

        `supply_limits` caps how much of an item the factory can get per tick.
        If the plan goes over, that item is priced higher and the chain is
        planned again. If it never fits, the closest plan is returned with its
        `problems`.

        `boost` gives an item (or "power") extra capacity on top of the
        headroom: 1.25 is a quarter more. `at_least` plans for this much of an
        item per tick, for makers that take more than the factory needs.
        """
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
        linked = self._linked_byproducts(order)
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
                break  # pricing things higher won't help
            for item in over:
                scarcity[item] *= 2
        return min(plans, key=lambda p: (max(x.severity for x in p.problems), p.cost))

    # ------------------------------------------------------------ what it has to work with
    def _caps(self, order: list[str], limits: Mapping[str, float]) -> dict[str, float]:
        caps = {}
        for item, cap in limits.items():
            self.switch.chain.get_recipe(item)
            caps[item] = require_number(f"Supply limit for '{item}'", cap, minimum=0)
        for item in order:
            if item in self.switch.supply:
                caps[item] = min(caps.get(item, math.inf), self.supplier.Most(item))
        return {item: cap for item, cap in caps.items() if cap < math.inf}

    def _linked_byproducts(self, order: list[str]) -> set[str]:
        """Items whose byproduct the plan needs somewhere."""
        if not self.switch.will("byproducts"):
            return set()
        return {
            item for item in order
            if item not in self.switch.supply
            and any(name in order for name in self.switch.chain.get_recipe(item).get("Byproduct", {}))
        }

    def _price(
        self, order: list[str], options: dict[str, list[ParcelOption]], scarcity: dict[str, float], weights: Weights
    ) -> tuple[dict[str, list[Priced]], dict[str, float]]:
        """What every setup costs, and what one of every raw material does."""
        per_parcel = max(weights.parcels, TIE_BREAK)
        per_raw = max(weights.raw_material, TIE_BREAK) / RAW_UNIT
        per_energy = max(weights.energy, TIE_BREAK) / ENERGY_UNIT
        if self.power_source is not None:
            per_energy += per_parcel / self.power_source.parcel_energy(self.power_parcel)
        if self.burns_coal:
            per_energy += COAL_PER_ENERGY * per_raw * scarcity[COAL]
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
                    scarcity[item] * (per_parcel * (1 + option.connections / (MAX_CONNECTIONS - 2)) + option.idle * per_energy),
                    own + scarcity[item] * sum(qty * prices[name] for name, qty in takes),
                    self.switch.parcels[option.parcel].slots,
                    own,
                    own + sum(qty * lowest[name] for name, qty in takes),
                    takes,
                ))
            prices[item] = min(entry.fixed / entry.option.output + entry.unit for entry in priced[item])
            lowest[item] = min(entry.least for entry in priced[item])
        return priced, {item: prices[item] for item in order if item in self.switch.supply}

    # ------------------------------------------------------------ putting a plan together
    def _build(
        self, product: str, rate: float, order: list[str], options: dict[str, list[ParcelOption]],
        caps: dict[str, float], scarcity: dict[str, float], weights: Weights,
    ) -> Plan:
        priced, raw = self._price(order, options, scarcity, weights)
        draft = self._swap(product, rate, order, priced, raw)
        chosen, needs, used = draft.chosen, draft.needs, draft.used

        steps = {}
        for item, (entry, ask) in chosen.items():
            parcels = entry.parcels(ask)
            option = self.producer.Trim(entry.option, ask.able / parcels, last=item == product)
            steps[item] = Step(item, option, ask.needed, parcels, entry.cost(ask), self._alternatives(priced[item], entry, ask))

        energy = self._energy(chosen)
        supply = {}
        for item in order:
            if item in self.switch.supply and needs[item] > TOLERANCE:
                enough = min(needs[item] * self._room(item), self.supplier.Most(item))
                supply[item] = replace(self.supplier.Best(item, enough), needed=needs[item])

        power = self._power(energy)
        cost = weights.parcels * (sum(step.parcels for step in steps.values()) + power.parcels)
        cost += weights.energy * energy / ENERGY_UNIT
        cost += weights.raw_material * sum(option.needed for option in supply.values()) / RAW_UNIT
        return Plan(product, rate, steps, supply, used, power, cost, self._problems(needs, caps, supply))

    def _swap(
        self, product: str, rate: float, order: list[str], priced: dict[str, list[Priced]], raw: Mapping[str, float]
    ) -> Draft:
        """Works like a bubble sort: go past every item, swap its setup when that makes the
        whole factory cheaper, and start over until nothing gets swapped anymore.

        The first draft prices ingredients as if their parcels are always full. With a
        beacon running in a parcel that mostly waits, they cost a lot more than that.
        """
        best = self._settle(product, rate, order, priced, raw)
        for _ in range(MAX_PASSES):
            picked = self._pass(product, rate, order, priced, raw, best)
            if picked == best.picked:
                break
            draft = self._settle(product, rate, order, priced, raw, picked)
            if draft.cost >= best.cost - TOLERANCE:
                break  # it only looked better with what came on the side before
            best = draft
        return best

    def _pass(
        self, product: str, rate: float, order: list[str], priced: dict[str, list[Priced]], raw: Mapping[str, float],
        draft: Draft,
    ) -> dict[str, Priced]:
        """Past every item once, the product first."""
        picked = draft.picked
        made = [item for item in order if item in picked]
        needs: defaultdict[str, float] = defaultdict(float, {product: rate})
        spent = 0.0  # on the items it already went past

        def build(item: str, entry: Priced, needs: defaultdict[str, float]) -> float:
            """Adds what the item takes to `needs`, and gives what its parcels cost."""
            ask = self._ask(item, product, needs[item], draft.free)
            if ask.needed <= TOLERANCE:
                return 0.0
            for name, qty in entry.takes:
                needs[name] += qty * ask.needed
            return entry.parcels(ask) * entry.fixed + ask.needed * entry.own

        def rest(number: int, needs: defaultdict[str, float], cost: float, limit: float) -> float:
            """The whole factory, from this item down. Stops counting above the limit."""
            for item in made[number:]:
                cost += build(item, picked[item], needs)
                if cost >= limit:
                    return cost
            return cost + sum(needs[item] * price for item, price in raw.items())

        for number, item in enumerate(made):
            ask = self._ask(item, product, needs[item], draft.free)
            if ask.needed > TOLERANCE:
                # Like a quick sort, put aside what can't beat the current setup before trying the others
                without = rest(number + 1, needs.copy(), spent, math.inf)
                trial = needs.copy()
                lowest = rest(number + 1, trial, spent + build(item, picked[item], trial), math.inf)
                tries = sorted(
                    ((without + entry.parcels(ask) * entry.fixed + ask.needed * entry.least, place)
                     for place, entry in enumerate(priced[item])),
                )
                for at_best, place in tries:
                    if at_best >= lowest - TOLERANCE:
                        break
                    entry = priced[item][place]
                    trial = needs.copy()
                    cost = rest(number + 1, trial, spent + build(item, entry, trial), lowest)
                    if cost < lowest - TOLERANCE:
                        lowest, picked[item] = cost, entry
            spent += build(item, picked[item], needs)
        return picked

    def _cost(self, chosen: Mapping[str, Choice], needs: Mapping[str, float], raw: Mapping[str, float]) -> float:
        """What the whole factory really costs, half empty parcels included."""
        cost = sum(needs[item] * price for item, price in raw.items())
        for item, (entry, ask) in chosen.items():
            cost += entry.parcels(ask) * entry.fixed + ask.needed * entry.own
        return cost

    def _settle(
        self, product: str, rate: float, order: list[str], priced: dict[str, list[Priced]], raw: Mapping[str, float],
        picked: Mapping[str, Priced] | None = None,
    ) -> Draft:
        """Choose setups until what is made on the side matches what the plan counts on.

        Sulfur from the refineries saves sulfur plants, which then need less
        petroleum, which makes less sulfur. Going round a few times settles it.
        """
        free: dict[str, float] = {}
        lowest: dict[str, float] = {}
        for round_ in range(MAX_ROUNDS + 1):
            if round_ == MAX_ROUNDS:
                free = lowest  # keeps jumping between two answers, so count on the least
            chosen, needs, used = self._choose_all(product, rate, order, priced, free, picked or {})
            made = self._on_the_side(chosen)
            if round_ == MAX_ROUNDS or all(abs(made[item] - free.get(item, 0.0)) < TOLERANCE for item in made):
                break
            if round_ >= MAX_ROUNDS // 2:
                lowest = {item: min(amount, lowest.get(item, amount)) for item, amount in made.items()}
            free = made
        burnt = self._energy(chosen) * COAL_PER_ENERGY if self.burns_coal else 0.0  # its price is in the energy
        own_needs = {**needs, COAL: needs[COAL] - burnt}
        return Draft(chosen, needs, used, free, self._cost(chosen, own_needs, raw))

    def _choose_all(
        self, product: str, rate: float, order: list[str], priced: dict[str, list[Priced]], free: Mapping[str, float],
        picked: Mapping[str, Priced],
    ) -> tuple[dict[str, Choice], dict[str, float], dict[str, float]]:
        needs: defaultdict[str, float] = defaultdict(float, {product: rate})
        chosen: dict[str, Choice] = {}
        used: dict[str, float] = {}
        for item in order:
            if item in self.switch.supply:
                continue
            ask = self._ask(item, product, needs[item], free)
            needs[item] = max(needs[item], self.at_least.get(item, 0.0))
            used[item] = needs[item] - ask.needed
            if ask.needed <= TOLERANCE:
                continue
            entry = picked.get(item) or min(priced[item], key=lambda candidate: candidate.rank(ask))
            chosen[item] = entry, ask
            for name, qty in entry.option.inputs.items():
                needs[name] += qty * ask.needed / entry.option.output
        if self.burns_coal:
            needs[COAL] += self._energy(chosen) * COAL_PER_ENERGY
        return chosen, needs, {item: amount for item, amount in used.items() if amount > TOLERANCE}

    def _ask(self, item: str, product: str, need: float, free: Mapping[str, float]) -> Ask:
        """What's left for the parcels, after what comes on the side."""
        # Nothing holds the product back, so spare makers would only take more inputs
        room = self.boost.get(item, 1.0) if item == product else self._room(item)
        need = max(need, self.at_least.get(item, 0.0))
        needed = need - min(free.get(item, 0.0) / room, need)
        return Ask(needed, needed * room)

    def _room(self, name: str) -> float:
        """How much more than needed it should be able to give."""
        return (1 + self.switch.headroom) * self.boost.get(name, 1.0)

    def _on_the_side(self, chosen: Mapping[str, Choice]) -> dict[str, float]:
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
        buildings = math.ceil(energy * self._room(POWER) / self.power_source.energy - TOLERANCE)
        parcels = math.ceil(buildings / self.power_parcel.slots)
        return Power(
            self.switch.power, energy, parcels, math.ceil(buildings / parcels), self.power_parcel.name,
            coal=energy * COAL_PER_ENERGY if self.burns_coal else 0.0,
            coal_ash=energy * ASH_PER_ENERGY if self.burns_coal else 0.0,
        )

    def _alternatives(self, priced: list[Priced], chosen: Priced, ask: Ask) -> list[ParcelOption]:
        """The best setup of every other kind: another parcel, or other beacons."""
        best: dict[tuple, Priced] = {}
        for entry in priced:
            kind = entry.option.parcel, entry.option.beacon_type
            if kind not in best or entry.rank(ask) < best[kind].rank(ask):
                best[kind] = entry
        best.pop((chosen.option.parcel, chosen.option.beacon_type), None)
        ranked = sorted(best.values(), key=lambda entry: entry.rank(ask))
        return [entry.option for entry in ranked[:ALTERNATIVES]]

    def _problems(self, needs: Mapping[str, float], caps: Mapping[str, float], supply: Mapping[str, SupplyOption]) -> list[Problem]:
        problems = [
            Problem("supply", f"Needs {needs[item]:g} {item}, but only {cap:g} is available.", needs[item], cap, item)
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
