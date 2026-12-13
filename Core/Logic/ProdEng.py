import math
from collections.abc import Mapping
from dataclasses import dataclass

from Core.Data.recipes import ingredients_of
from Core.errors import InvalidInput, lookup, require_number, require_whole
from Core.Logic.Nodes import STORAGE, TOLERANCE
from Core.Logic.Optimizer import ParcelOption
from Core.Logic.Production import Producer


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

    def Setups(self, item: str) -> list[ParcelOption]:
        """Every parcel that works. Can be given to the Optimizer as `produce`."""
        producer = self.producer
        _, max_slots = producer.Con_Req(producer.chain.get_recipe(item))
        producer.Setup(item, 1, 0)  # a bad item or a link that is too small should say why

        found = []
        for makers in range(1, max_slots + 1):
            for beacons in range(max_slots - makers + 1):
                for kind in producer.bonus if beacons else ("Speed",):
                    try:
                        found.append(producer.Setup(item, makers, beacons, kind))
                    except InvalidInput:
                        continue  # over storage or out of links
        return found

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

    def Sim(
        self,
        option: ParcelOption,
        supply: Mapping[str, float] | None = None,
        take: float | None = None,
        power: float = 1.0,
        ticks: int = 2000,
        quirks: bool = False,
    ) -> Run:
        """Run one parcel from empty.

        supply: what arrives of each input per tick. Anything not listed is never short.
        take:   most output the links carry away per tick. None is everything.
        power:  share of the power demand the factory can cover, 0 to 1.
        """
        item = option.recipe
        recipe = self.producer.chain.get_recipe(item)
        ingredients = ingredients_of(recipe)
        ticks = require_whole("Ticks", ticks, minimum=2)
        power = require_number("Power", power, minimum=0)
        if power > 1:
            raise InvalidInput(f"Power is a share from 0 to 1, got {power:g}.")
        if recipe["Energy"] == 0:
            power = 1.0  # smelters and kilns don't use power
        arrives = dict.fromkeys(ingredients, math.inf)
        for name, rate in (supply or {}).items():
            lookup(ingredients, name, f"input of '{item}'")
            arrives[name] = require_number(f"Supply of '{name}'", rate, minimum=0)
        leaves = math.inf if take is None else require_number("Take", take, minimum=0)

        bonus = self.producer.bonus[option.beacon_type] * option.beacons if option.beacon_type else 0.0
        made_each = recipe["output"] * (1 + bonus) * power
        used_each = (1 + bonus if option.beacon_type == "Speed" else 1.0) * (power ** 2 if quirks else power)

        stock = dict.fromkeys(ingredients, 0.0)
        waiting = 0.0  # output not taken yet
        history: list[float] = []
        used_log: list[float] = []
        for _ in range(ticks):
            running = min([option.buildings, *(
                max(0, math.floor(stock[name] / qty + TOLERANCE)) for name, qty in ingredients.items()
            )])
            full = running * made_each
            made = min(full, STORAGE - waiting)
            used = running * used_each * made / full if full else 0.0

            waiting += made
            waiting -= min(waiting, leaves)
            for name, qty in ingredients.items():
                stock[name] -= used * qty
                stock[name] += min(arrives[name], STORAGE - stock[name])
                if quirks:
                    stock[name] = max(stock[name], 0.0)
            history.append(made)
            used_log.append(used)

        settled = ticks // 2  # the first half is for filling up
        output = sum(history[settled:]) / (ticks - settled)
        recipes_used = sum(used_log[settled:]) / (ticks - settled)

        full_rate = option.buildings * recipe["output"] * (1 + bonus)
        shares = {
            name: arrives[name] / (option.buildings * qty * used_each) if used_each else math.inf
            for name, qty in ingredients.items()
        }
        # Compared with what it makes at this power, so the tightest limit is named
        shares["output"] = min(leaves, STORAGE) / (full_rate * power) if power else math.inf
        tightest = min(shares, key=lambda name: shares[name])
        held_back_by = None
        if shares[tightest] < 1 - TOLERANCE:
            held_back_by = tightest
        elif power < 1:
            held_back_by = "power"

        return Run(
            output=round(output, 2),
            inputs={name: round(qty * recipes_used, 2) for name, qty in ingredients.items()},
            uptime=round(output / option.output, 4),
            first_output=next((tick for tick, made in enumerate(history, 1) if made > 0), None),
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
