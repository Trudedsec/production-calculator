import sys
import os
import logging
import pandas as pd
import json
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, List, Tuple
from root.data.recipes import Production_Chain, EXTRACTED_RESOURCES
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
# Set up logging with enhanced configuration
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class BreakdownBase:
    def __init__(self, production_chain: Production_Chain, target_recipe=None):
        self.target_recipe = target_recipe
        self.production_chain = production_chain
        self.EXTRACTED_RESOURCES = EXTRACTED_RESOURCES

class Ext_BrkDwn(BreakdownBase):
    @lru_cache(maxsize=None)
    def BrkDwn_Raw(self, product: str, amount: float) -> pd.DataFrame:
        raw_materials = defaultdict(float)
        self.Trk_Ext_Ing(product, amount, raw_materials)
        return pd.DataFrame(raw_materials.items(), columns=['Ingredient', 'Quantity'])

    def Trk_Ext_Ing(self, product: str, amount: float, raw_materials: defaultdict):
        recipe = self.production_chain.get_recipe(product)
        if not recipe:
            logging.error(f"Recipe for '{product}' not found.")
            return

        output_quantity = recipe.get('output', 1)
        num_batches = amount / output_quantity

        for ingredient, qty in recipe.items():
            if ingredient == 'output':
                continue

            total_qty_needed = qty * num_batches

            if ingredient in self.EXTRACTED_RESOURCES:
                raw_materials[ingredient] += total_qty_needed
            else:
                self.Trk_Ext_Ing(ingredient, total_qty_needed, raw_materials)

class Prod_BrkDwn(BreakdownBase):
    def BrkDown_Comp_1(self, product: str, amount: float) -> pd.DataFrame:
        breakdown_list = []
        breakdown_list.append((product, product, amount, 'Source Product', 0))
        self.Trk_Comp_1(product, amount, breakdown_list, level=1)  # Start recursive breakdown at level 1
        return pd.DataFrame(breakdown_list, columns=['Source Product', 'Ingredient', 'Amount', 'Type', 'Level'])

    def Trk_Comp_1(self, product: str, amount: float, breakdown_list: List[Tuple[str, str, float, str, int]], level: int):
        recipe = self.production_chain.get_recipe(product)
        if not recipe:

            return

        output_quantity = recipe.get('output', 1)
        num_batches = amount / output_quantity

        for ingredient, qty in recipe.items():
            if ingredient == 'output':
                continue

            scaled_qty = qty * num_batches
            type_of_ingredient = 'Raw Material' if ingredient in self.EXTRACTED_RESOURCES else 'Intermediate Product'
            breakdown_list.append((product, ingredient, scaled_qty, type_of_ingredient, level))

            if type_of_ingredient == 'Intermediate Product':
                self.Trk_Comp_1(ingredient, scaled_qty, breakdown_list, level + 1)

class BreakdownManager:
    def __init__(self, production_chain: Production_Chain, target_recipe=None):
        # Define the base directory for temporary storage
        self.temp_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'resources', 'Temp'))

        self.production_chain = production_chain
        self.target_recipe = target_recipe  # Add this line to initialize target_recipe
        self.Ext_BrkDwn = Ext_BrkDwn(production_chain)
        self.producer_specialization = Prod_BrkDwn(production_chain)
        self.data_storage: Dict[str, pd.DataFrame] = {}

        # Ensure the main temp directory exists
        if not os.path.exists(self.temp_dir):
            os.makedirs(self.temp_dir)

    def get_BrkDwn_Raw(self, product: str, amount: float) -> pd.DataFrame:

        df = self.Ext_BrkDwn.BrkDwn_Raw(product, amount)
        self.data_storage[f"{product}_raw"] = df
        self._To_Temp(product, df, 'raw')
        return df

    def get_Prod_BrkDwn(self, product: str, amount: float) -> pd.DataFrame:

        df = self.producer_specialization.BrkDown_Comp_1(product, amount)

        # Extract only 'Ingredient' and 'Amount' columns
        df = df[['Ingredient', 'Amount']]
        self.data_storage[f"{product}_producer"] = df

        # Return only the essential columns for Producer
        return df
