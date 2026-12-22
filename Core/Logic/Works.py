from __future__ import annotations

import math
from collections.abc import Mapping

from Core.Data import COAL_ASH, COAL_PLANT, ingredients_of
from Core.Logic.Tick import Work


# CALC_MATH: Whole buildings an amount keeps going; 2 spare quartz is 0 more silicon buildings, as each takes 3.
def whole_makers(amount: float, each: float) -> int:
    return max(0, math.floor(amount / each + 1e-9))


# INFO: What a recipe's makers do in a parcel, with the parcel's beacon bonus.
def recipe_work(
    item: str, recipe: Mapping, count: int, storage: float, production: float = 1.0, speed: float = 1.0,
    beacon_energy: float = 0.0,
) -> Work:
    return Work(
        item, count, tuple(ingredients_of(recipe).items()),
        ((item, recipe["output"]), *recipe.get("Byproduct", {}).items()), storage,
        energy=recipe["Energy"], production=production, speed=speed, beacon_energy=beacon_energy,
    )


# INFO: What a parcel's coal plants do: burn coal, give power and leave coal ash.
def coal_work(count: int, storage: float) -> Work:
    return Work(
        COAL_ASH, count, tuple(COAL_PLANT.inputs.items()), tuple(COAL_PLANT.outputs.items()), storage,
        makes_energy=COAL_PLANT.energy,
    )
