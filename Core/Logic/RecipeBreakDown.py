from __future__ import annotations

import graphlib
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from graphlib import TopologicalSorter
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Set

import pandas as pd

from Core.Data import Production_Chain, EXTRACTED_RESOURCES
from Core.Data.recipes import ingredients_of
from Core.errors import TEMP, CycleError, require_number


@dataclass(frozen=True)
class TreeEdge:
    product: str
    ingredient: str
    qty_per_1: float
    level: int


# INFO: Breaks a product down into everything it takes to make it.
class BreakdownEngine:
    def __init__(self, production_chain: Production_Chain):
        self.production_chain = production_chain

    def is_raw(self, item: str) -> bool:
        return item in EXTRACTED_RESOURCES

    def raw_requirements(self, product: str, amount: float) -> Dict[str, float]:
        amount = require_number("Amount", amount, above=0)
        return {k: v * amount for k, v in self.per_unit_totals(product).items() if self.is_raw(k)}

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

    @lru_cache(maxsize=None)
    def per_unit_tree(self, product: str) -> List[TreeEdge]:
        edges: List[TreeEdge] = []
        self._accumulate_tree_per_unit(product, 1.0, edges, visited=set(), level=0)
        return edges

    @staticmethod
    @contextmanager
    def _visiting(product: str, visited: Set[str], level: int) -> Iterator[None]:
        if product in visited:
            raise CycleError(f"'{product}' needs itself to be made (found at level {level}).")
        visited.add(product)
        try:
            yield
        finally:
            visited.remove(product)

    def _accumulate_tree_per_unit(
        self,
        product: str,
        amount_out: float,
        edges: List[TreeEdge],
        visited: Set[str],
        level: int,
    ):
        recipe = self.production_chain.get_recipe(product)
        batches = amount_out / recipe.get("output", 1)

        with self._visiting(product, visited, level):
            for ingredient, qty in ingredients_of(recipe).items():
                need = qty * batches
                edges.append(TreeEdge(product, ingredient, need, level + 1))

                if not self.is_raw(ingredient):
                    self._accumulate_tree_per_unit(
                        ingredient, need, edges, visited, level + 1
                    )


def df_raw_from_dict(raws: Dict[str, float]) -> pd.DataFrame:
    df = pd.DataFrame(list(raws.items()), columns=["Ingredient", "Quantity"])
    return df.sort_values("Quantity", ascending=False).reset_index(drop=True)


def df_tree_from_edges(edges: Iterable[TreeEdge]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            (e.product, e.ingredient, e.qty_per_1, "Raw Material" if e.ingredient in EXTRACTED_RESOURCES else "Crafted", e.level)
            for e in edges
        ],
        columns=["Source Product", "Ingredient", "Amount", "Type", "Level"],
    )


# INFO: Gives the breakdown as tables.
class BreakdownManager:
    def __init__(self, production_chain: Production_Chain, temp_dir: str | Path = TEMP):
        self.engine = BreakdownEngine(production_chain)
        self.temp_dir = Path(temp_dir)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def get_BrkDwn_Raw(self, product: str, amount: float, save: bool = False) -> pd.DataFrame:
        df = df_raw_from_dict(self.engine.raw_requirements(product, amount))
        if save:
            df.to_parquet(self.temp_dir / f"{product}_raw.parquet")
        return df

    def get_Prod_BrkDwn(self, product: str, amount: float, save: bool = False) -> pd.DataFrame:
        df = df_tree_from_edges(self.engine.tree_breakdown(product, amount))
        if save:
            df.to_parquet(self.temp_dir / f"{product}_producer.parquet")
        return df
