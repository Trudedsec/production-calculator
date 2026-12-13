from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from Core.Data.recipes import ingredients_of
from Core.errors import InvalidInput, NoUsableOption, lookup, require_number, require_whole
from Core.Logic.Nodes import TOLERANCE
from Core.Logic.Options import ParcelOption
from Core.Logic.Production import Fit, Producer
from Core.Logic.Tick import Work, make


@dataclass(frozen=True)
class Run:
    """What a simulated parcel did. Rates are the average per tick once it settled."""
    output: float
    inputs: dict[str, float]
    uptime: float  # share of the parcel's full output, 0 to 1
    first_output: int | None  # tick the first output was made, None if it never was
    held_back_by: str | None  # the short ingredient, "power", "output", or None at full speed
    history: list[float]  # output made in every tick


class ProdEng:
    REQUIRED = Producer.REQUIRED

    # Projected() skips setups that make less than this share of the best one
    MIN_SHARE = 0.5

    def __init__(self, config: dict):
        self.producer = Producer(config)
        self.Resource_List = self.producer.Resource_List
        self._setups: dict[tuple, list[ParcelOption]] = {}

    def Setups(self, item: str, last: bool = False, byproducts: bool = False) -> list[ParcelOption]:
        """Every parcel worth building. Given to the Optimizer to choose from.

        For every parcel type, beacon count and number of links, only the fullest
        one is kept: with fewer makers the same parcel just makes less.
        """
        key = item, last, byproducts
        if key not in self._setups:
            self._setups[key] = self._find(item, last, byproducts)
        return self._setups[key]

    def _find(self, item: str, last: bool, byproducts: bool) -> list[ParcelOption]:
        producer = self.producer
        job = producer.Prepare(item, last, byproducts)
        found: list[ParcelOption] = []
        reasons: dict[str, str] = {}  # why not, by parcel
        for parcel in producer.parcels.values():
            for kind, one_beacon in {None: 0.0, **producer.bonus}.items():
                for beacons in range(1, parcel.slots) if kind else (0,):
                    bonus = one_beacon * beacons
                    speed = 1 + bonus if kind == "Speed" else 1.0
                    fullest: dict[int, tuple[int, Fit]] = {}
                    best = 0.0
                    for makers in range(1, parcel.slots - beacons + 1):
                        fit = producer.Try(job, parcel, makers, beacons, speed, bonus)
                        if isinstance(fit, str):
                            reasons.setdefault(parcel.name, fit)
                            break
                        if fit.output > best + TOLERANCE:
                            best = fit.output
                            fullest[sum(fit.links)] = makers, fit
                    found += [
                        producer.Option(job, parcel, makers, beacons, kind, bonus, fit)
                        for makers, fit in fullest.values()
                    ]
        if not found:
            most_links = max(producer.parcels.values(), key=lambda parcel: parcel.connections)
            raise NoUsableOption(f"'{item}' can't be built: {reasons[most_links.name]}")
        return found

    def Trim(self, option: ParcelOption, output: float, last: bool = False) -> ParcelOption:
        """The same parcel with only as many makers as it takes to reach `output`."""
        each = self.producer.chain.get_recipe(option.recipe)["output"]
        if option.beacon_type:
            each *= 1 + self.producer.bonus[option.beacon_type] * option.beacons
        makers = max(1, math.ceil(output / each - TOLERANCE))
        if makers >= option.buildings:
            return option
        return self.producer.Setup(
            option.recipe, makers, option.beacons, option.beacon_type or "Speed", option.parcel,
            last, bool(option.byproducts),
        )

    def Projected(self, item: str) -> dict[str, ParcelOption]:
        """3 ways to build it. One setup can win more than one of them."""
        setups = self.Setups(item)
        best = max(option.output for option in setups)
        strong = [option for option in setups if option.output >= best * self.MIN_SHARE]

        def power(option):
            return round(option.energy / option.output, 6)

        def materials(option):
            return round(sum(option.inputs.values()) / option.output, 6)

        return {
            "Most output": min(strong, key=lambda o: (-o.output, power(o))),
            "Least power": min(strong, key=lambda o: (power(o), -o.output)),
            "Least input": min(strong, key=lambda o: (materials(o), power(o))),
        }

    def Work(self, option: ParcelOption) -> Work:
        """The parcel's buildings, ready to simulate."""
        recipe = self.producer.chain.get_recipe(option.recipe)
        bonus = self.producer.bonus[option.beacon_type] * option.beacons if option.beacon_type else 0.0
        return Work(
            item=option.recipe,
            count=option.buildings,
            inputs=tuple(ingredients_of(recipe).items()),
            outputs=((option.recipe, recipe["output"]), *recipe.get("Byproduct", {}).items()),
            storage=self.producer.parcels[option.parcel].storage,
            energy=recipe["Energy"],
            production=1 + bonus,
            speed=1 + bonus if option.beacon_type == "Speed" else 1.0,
            beacon_energy=option.beacons * self.producer.bec_energy,
        )

    def Sim(
        self,
        option: ParcelOption,
        supply: Mapping[str, float] | None = None,
        take: float | None = None,
        power: float = 1.0,
        ticks: int = 2000,
        quirks: bool = False,
    ) -> Run:
        """Run one parcel from empty. FactorySim runs a whole factory.

        supply: what arrives of each input per tick. Anything not listed arrives as fast as its links allow.
        take:   most output that leaves per tick. None is as fast as its links allow.
        power:  share of the power demand the factory can cover, 0 to 1.
        quirks: copy what looks like mistakes in the game as well (see Tick.make).
        """
        item = option.recipe
        work = self.Work(option)
        ticks = require_whole("Ticks", ticks, minimum=2)
        power = require_number("Power", power, minimum=0)
        if power > 1:
            raise InvalidInput(f"Power is a share from 0 to 1, got {power:g}.")
        if work.energy == 0:
            power = 1.0  # smelters and kilns don't use power

        job = self.producer.Prepare(item)
        arrives = {name: option.links.get(name, 1) * link for name, _, link in job.inputs}
        for name, rate in (supply or {}).items():
            lookup(arrives, name, f"input of '{item}'")
            arrives[name] = min(arrives[name], require_number(f"Supply of '{name}'", rate, minimum=0))
        leaves = option.links.get(item, 1) * job.out_link
        if take is not None:
            leaves = min(leaves, require_number("Take", take, minimum=0))

        stock = dict.fromkeys(arrives, 0.0)
        history: list[float] = []
        used: list[float] = []
        for _ in range(ticks):
            made = make(work, stock, power, 0.0, quirks)
            used.append(made.used)
            history.append(made.output)
            stock[item] = stock.get(item, 0.0) - min(stock.get(item, 0.0), leaves)
            for name in option.byproducts:
                stock[name] = 0.0
            for name, rate in arrives.items():
                stock[name] += min(rate, work.storage - stock[name])
                if quirks:
                    stock[name] = max(stock[name], 0.0)

        settled = ticks // 2  # the first half is for filling up
        output = sum(history[settled:]) / (ticks - settled)
        crafts = sum(used[settled:]) / (ticks - settled)
        inputs = {name: qty * crafts * (power if quirks else 1) for name, qty in work.inputs}

        # What every limit allows, next to what the makers could do with this much power
        full = work.count * work.outputs[0][1] * work.production * power
        shares = {
            name: arrives[name] / (work.count * qty * work.speed * power) if power else math.inf
            for name, qty in work.inputs
        }
        shares["output"] = min(leaves, work.storage) / full if power else math.inf
        tightest = min(shares, key=lambda name: shares[name])
        held_back_by = None
        if shares[tightest] < 1 - TOLERANCE:
            held_back_by = tightest
        elif power < 1:
            held_back_by = "power"

        return Run(
            output=round(output, 2),
            inputs={name: round(rate, 2) for name, rate in inputs.items()},
            uptime=round(output / option.output, 4),
            first_output=next((tick for tick, amount in enumerate(history, 1) if amount > 0), None),
            held_back_by=held_back_by,
            history=history,
        )

    def producers_needed(self) -> dict[str, dict[str, int]]:
        """Parcels each projected option takes for every item in df_prod."""
        return {
            item: {
                name: math.ceil(require_number(f"Quantity of '{item}'", qty, above=0) / option.output - TOLERANCE)
                for name, option in self.Projected(item).items()
            }
            for item, qty in self.Resource_List
        }
