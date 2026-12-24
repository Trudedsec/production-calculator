from __future__ import annotations

import graphlib
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from graphlib import TopologicalSorter
from pathlib import Path
from typing import Dict, List

import pandas as pd

from Core.Data import EXTRACTED_RESOURCES, Production_Chain, ingredients_of, shown_name
from Core.errors import TEMP, CycleError, InvalidInput, require_number
from Core.Logic.Works import whole_makers


@dataclass(frozen=True)
class TreeEdge:
    product: str
    ingredient: str
    qty_per_1: float
    level: int


@dataclass(frozen=True)
class Reach:
    item: str
    have: float
    product: str
    want: float
    needs: float
    most: float
    between: Dict[str, float]
    also: Dict[str, float]
    more: int = 0

    @property
    def can(self) -> bool:
        return self.needs <= self.have * (1 + 1e-9)

    @property
    def left(self) -> float:
        return self.have - self.needs


# INFO: Breaks a product down into everything it takes to make it.
class BreakdownEngine:
    def __init__(self, production_chain: Production_Chain):
        self.production_chain = production_chain

    def is_raw(self, item: str) -> bool:
        return item in EXTRACTED_RESOURCES

    def raw_requirements(self, product: str, amount: float) -> Dict[str, float]:
        return {k: v for k, v in self.total_requirements(product, amount).items() if self.is_raw(k)}

    def tree_breakdown(self, product: str, amount: float) -> List[TreeEdge]:
        amount = require_number("Amount", amount, above=0)
        edges = self.per_unit_tree(product)
        return [
            TreeEdge(e.product, e.ingredient, e.qty_per_1 * amount, e.level)
            for e in edges
        ]

    def total_requirements(self, product: str, amount: float) -> Dict[str, float]:
        amount = require_number("Amount", amount, above=0)
        per_unit = self.per_unit_totals(product)
        return {k: v * amount for k, v in per_unit.items()}

    @lru_cache(maxsize=None)
    def per_unit_totals(self, product: str) -> Dict[str, float]:
        totals: Dict[str, float] = defaultdict(float, {product: 1.0})

        for item in self.products_first(product):
            if self.is_raw(item):
                continue
            recipe = self.production_chain.get_recipe(item)
            batches = totals[item] / recipe.get("output", 1)
            for ingredient, qty in ingredients_of(recipe).items():
                totals[ingredient] += qty * batches
        return dict(totals)

    def products_first(self, product: str) -> List[str]:
        ingredients: Dict[str, List[str]] = {}
        to_visit = [product]
        while to_visit:
            item = to_visit.pop()
            if item in ingredients:
                continue
            recipe = {} if self.is_raw(item) else self.production_chain.get_recipe(item)
            ingredients[item] = list(ingredients_of(recipe))
            to_visit.extend(ingredients[item])

        try:
            order = list(TopologicalSorter(ingredients).static_order())
        except graphlib.CycleError as error:
            loop = " -> ".join(reversed(error.args[1]))
            raise CycleError(f"'{product}' has a recipe loop: {loop}.") from error
        return order[::-1]

    # CALC_MATH: A rate rounded down to whole buildings of the product; under one building it stays, as that one runs part of the time.
    def whole_rate(self, product: str, rate: float) -> float:
        each = self.production_chain.get_recipe(product)["output"]
        return whole_makers(rate, each) * each or rate

    # CALC_MATH: For each product that uses this item, how much its whole buildings make if the whole rate goes to it.
    def supported_by(self, item: str, rate: float) -> Dict[str, float]:
        rate = require_number("Rate", rate, above=0)
        self.production_chain.get_recipe(item)
        return {
            product: self.whole_rate(product, rate / self.per_unit_totals(product)[item])
            for product in self.production_chain.production_chain
            if product != item and self.per_unit_totals(product).get(item, 0) > 0
        }

    # CALC_MATH: Whether an item rate reaches a product rate, and the most it can reach.
    def reach(self, item: str, have: float, product: str, want: float) -> Reach:
        have = require_number("Rate you have", have, above=0)
        totals = self.total_requirements(product, want)
        self.production_chain.get_recipe(item)
        if product == item:
            raise InvalidInput(f"{shown_name(item)} is both the supply and the product. Pick another product.")
        if totals.get(item, 0) <= 0:
            raise InvalidInput(f"{shown_name(product)} isn't made from {shown_name(item)}.")
        between = {
            name: qty for name, qty in totals.items()
            if name not in (item, product) and self.per_unit_totals(name).get(item, 0) > 0
        }
        also = {name: qty for name, qty in self.raw_requirements(product, want).items() if name != item}
        most = have / totals[item] * want
        more = whole_makers(most - want, self.production_chain.get_recipe(product)["output"])
        return Reach(item, have, product, want, totals[item], self.whole_rate(product, most), between, also, more)

    def steps_away(self, item: str) -> Dict[str, int]:
        users: Dict[str, List[str]] = defaultdict(list)
        for product, recipe in self.production_chain.production_chain.items():
            for ingredient in ingredients_of(recipe):
                users[ingredient].append(product)
        steps = {item: 0}
        reached = [item]
        for found in reached:
            for product in users[found]:
                if product not in steps:
                    steps[product] = steps[found] + 1
                    reached.append(product)
        return steps

    @lru_cache(maxsize=None)
    def per_unit_tree(self, product: str) -> List[TreeEdge]:
        self.products_first(product)
        edges: List[TreeEdge] = []

        def grow(item: str, amount: float, level: int) -> None:
            recipe = self.production_chain.get_recipe(item)
            batches = amount / recipe.get("output", 1)
            for ingredient, qty in ingredients_of(recipe).items():
                edges.append(TreeEdge(item, ingredient, qty * batches, level + 1))
                if not self.is_raw(ingredient):
                    grow(ingredient, qty * batches, level + 1)

        grow(product, 1.0, 0)
        return edges


# INFO: Gives the breakdown as tables.
class BreakdownManager:
    def __init__(self, production_chain: Production_Chain, temp_dir: str | Path = TEMP):
        self.engine = BreakdownEngine(production_chain)
        self.temp_dir = Path(temp_dir)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def get_BrkDwn_Raw(self, product: str, amount: float, save: bool = False) -> pd.DataFrame:
        raw = self.engine.raw_requirements(product, amount)
        df = pd.DataFrame(list(raw.items()), columns=["Ingredient", "Quantity"])
        df = df.sort_values("Quantity", ascending=False).reset_index(drop=True)
        if save:
            df.to_parquet(self.temp_dir / f"{product}_raw.parquet")
        return df

    def get_Prod_BrkDwn(self, product: str, amount: float, save: bool = False) -> pd.DataFrame:
        df = pd.DataFrame(
            [
                (e.product, e.ingredient, e.qty_per_1, "Raw Material" if self.engine.is_raw(e.ingredient) else "Crafted", e.level)
                for e in self.engine.tree_breakdown(product, amount)
            ],
            columns=["Source Product", "Ingredient", "Amount", "Type", "Level"],
        )
        if save:
            df.to_parquet(self.temp_dir / f"{product}_producer.parquet")
        return df

    def get_Supported(self, item: str, rate: float) -> pd.DataFrame:
        supported = self.engine.supported_by(item, rate)
        steps = self.engine.steps_away(item)
        rows = []
        for product, amount in supported.items():
            raw = self.engine.raw_requirements(product, amount)
            also = ", ".join(f"{name} {qty:,.4g}" for name, qty in sorted(raw.items(), key=lambda pair: -pair[1]) if name != item)
            rows.append((product, amount, steps[product], also))
        df = pd.DataFrame(rows, columns=["Product", "Supported", "Steps", "Also needs"])
        return df.sort_values(["Steps", "Supported"], ascending=[True, False]).reset_index(drop=True)
