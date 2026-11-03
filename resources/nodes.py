# INFO: MAIN IMPORTS FOR THE MODULE
import sys
import os
import pandas as pd
from typing import List, Dict, Optional, Tuple
from math import ceil
import math
from dataclasses import dataclass
from functools import lru_cache


sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from root.data.logicgates import Gates
from root.data.recipes import Production_Chain ,EXTRACTED_RESOURCES
from root.data.upgrades import TechUpgrades
from root.data.beacons import BeaconSettings
from root.resources.extractors import Extractors
from root.resources.Producers import Producer, ProducerParcel
from root.Calculators.BrkDwnPcs import BreakdownManager

@dataclass
class TechManager(TechUpgrades):
    node_out: int
    edge_thr: float
    nd_limits: int
    tech_tier: int
    extraction_tier: float

    def __post_init__(self):
        super().__init__()


class ConstraintsManager:
    def __init__(self):
        # Hard Limits
        self.T_con = 20
        self.MaxT_Rate = 1250


class NodeBuilder:
    def __init__(self, recipe_name: str, target_amount: float, min_yield: float, production_chain: Production_Chain, upgrades_instance: Optional[TechManager] = None, extractor_tuple: Optional[Tuple[BeaconSettings, TechManager]] = None) -> None:

        self.recipe_name = recipe_name
        self.target_amount = target_amount
        self.min_yield = min_yield / 100
        self.production_chain = production_chain
        self.breakdown_manager = BreakdownManager(self.production_chain)
        self.recipe = self.production_chain.get_recipe(recipe_name)
        self.upgrades = upgrades_instance if upgrades_instance else TechUpgrades()

        if isinstance(self.upgrades, TechManager):
            self.N_out = self.upgrades.node_out
            self.E_thr = self.upgrades.edge_thr
            self.T_lim = self.upgrades.nd_limits
            self.E_tier = self.upgrades.extraction_tier

        if extractor_tuple:
            self.beacon_settings, self.upgrades = extractor_tuple


    # INFO: Restrictions / bottleneck constraints
    async def set_upgrade_settings_from_data(self, upgrade_settings: TechManager) -> None:

        self.upgrades = upgrade_settings
        self.N_out = self.upgrades.node_output_tech
        self.E_thr = self.upgrades.edge_throughput
        self.T_lim = self.upgrades.nd_limit
        self.T_T = self.upgrades.node_output_tech
        self.E_tier = self.upgrades.extraction_tier

class NodeCrack:

    def __init__(self, builder: NodeBuilder) -> None:

        self.recipe_name = builder.recipe_name
        self.target_amount = builder.target_amount
        self.production_chain = builder.production_chain
        self.breakM = BreakdownManager(self.production_chain)
        self.breakdown_results = None

    def BrkDwn(self):

        brkDwn_Rs = self.breakM.get_Prod_BrkDwn(self.recipe_name, self.target_amount)
        self.breakdown_results = brkDwn_Rs
        return brkDwn_Rs

    async def ProductBreakDown(self):
        if self.breakdown_results is None:
            raise ValueError("Breakdown results have not been initialized. Please run BrkDwn() first.")

        extracted_ingredients = []
        produced_ingredients = []

        # Filter Breakdown Results
        for index, row in self.breakdown_results.iterrows():
            ingredient = row['Ingredient']
            amount = row['Amount']
            if ingredient in EXTRACTED_RESOURCES:
                extracted_ingredients.append((ingredient, amount))
            else:
                produced_ingredients.append((ingredient, amount))


        pd.DataFrame(extracted_ingredients, columns=['Ingredient', 'Amount'])
        pd.DataFrame(produced_ingredients, columns=['Ingredient', 'Amount'])


        return extracted_ingredients, produced_ingredients


class Ext_Call:
    def __init__(self, builder: NodeBuilder, extractor_class: Extractors) -> None:

        self.Extracted_ingredients = []
        self.builder = builder
        self.production_chain = builder.production_chain
        self.recipe_name = builder.recipe_name
        self.target_amount = builder.target_amount
        self.upgrades_instance = builder.upgrades
        self.beacon_settings = builder.beacon_settings
        self.results_log: Dict[str, Dict[str, float]] = {}
        self.extractor_instances = []

    @classmethod
    async def create(cls, builder: NodeBuilder, extractor_class: Extractors):

        node_crack = NodeCrack(builder)
        node_crack.BrkDwn()
        extracted_ingredients, _ = await node_crack.ProductBreakDown()


        instance = cls(builder, extractor_class)

        # Add breakdown ingredients and initialize extractors
        await instance.add_breakdown_ingredients(extracted_ingredients)
        await instance.initialize_extractors()
        return instance

    async def add_breakdown_ingredients(self, extracted_ingredients: List[Tuple[str, float]]) -> None:

        self.Extracted_ingredients.extend(extracted_ingredients)

    async def initialize_extractors(self):
        if not self.Extracted_ingredients:
            raise ValueError("Extracted ingredients list is empty. Please add ingredients before initializing extractors.")


        # Iterate over extracted ingredients and create extractor instances
        for ingredient, amount in self.Extracted_ingredients:
            extractor_instance = Extractors(
                recipe_name=ingredient,
                target_amount=amount,
                min_yield=self.builder.min_yield,
                production_chain=self.production_chain,
                beacons_instance=self.beacon_settings,
                upgrades_instance=self.upgrades_instance
            )
            self.extractor_instances.append(extractor_instance)
            await extractor_instance.set_beacon_settings_from_data(self.beacon_settings)
            await extractor_instance.set_upgrade_settings_from_data(self.upgrades_instance)


            boosted_rate = extractor_instance.calculate_max_output()
            extractors_needed = extractor_instance.calculate_total_extractors_needed()
            self.Extr_Res(ingredient, boosted_rate, extractors_needed)

    def Extr_Res(self, ingredient, boosted_rate, extractors_needed):
        extractor_slots = self.extractor_instances[-1].ext_slots
        self.results_log[ingredient] = {
            'boosted_rate': boosted_rate,
            'extractors_needed': extractors_needed,
            'extractor_slots': extractor_slots
        }

    def get_results(self) -> Dict[str, Dict[str, float]]:

        return self.results_log


class Prod_Call:
    def __init__(self, Builder: NodeBuilder, Prod_cls: Producer, Prod_Parc: ProducerParcel) -> None:
        self.produced_ingredients: List[Tuple[str, float]] = []
        self.builder = Builder
        self.production_chain = Builder.production_chain
        self.recipe_name = Builder.recipe_name
        self.target_amount = Builder.target_amount
        self.upgrades_instance = Builder.upgrades
        self.beacon_settings = Builder.beacon_settings
        self.results_log = {}
        self.Prod_cls = Prod_cls
        self.Prod_Parc = Prod_Parc

    @classmethod
    async def create(cls, Builder: NodeBuilder, Prod_cls: Producer, Prod_Parc: ProducerParcel):
        # Perform ingredient breakdown using NodeCrack
        node_crack = NodeCrack(Builder)
        node_crack.BrkDwn()
        _, produced_ingredients = await node_crack.ProductBreakDown()

        # Instantiate Prod_Call
        instance = cls(Builder, Prod_cls, Prod_Parc)

        # Add breakdown ingredients and initialize producers
        await instance.add_breakdown_ingredients(produced_ingredients)
        await instance.initialize_producers()
        return instance

    async def add_breakdown_ingredients(self, produced_ingredients: List[Tuple[str, float]]) -> None:

        self.produced_ingredients.extend(produced_ingredients)

    async def initialize_producers(self):


        self.final_configs = {}  # To store final_config for each ingredient

        for ingredient, amount in self.produced_ingredients:
            producer_instance = self.Prod_cls(
                recipe_name=ingredient,
                target_amount=amount,
                production_chain=self.production_chain,
                beacons_instance=self.beacon_settings,
                upgrades=self.upgrades_instance
            )

            # Retrieve optimized configurations and final_config
            self.final_configs[ingredient] = await producer_instance.ConFig()
            self.results_log[ingredient] = self.final_configs[ingredient]

    def get_results(self) -> Dict[str, Dict[str, float]]:
        return self.results_log

class NodeBank:
    def __init__(self, builder: NodeBuilder, Crack: NodeCrack, constraints: ConstraintsManager, Tech_data: TechManager, ExCall: Ext_Call, PrCall: Prod_Call, ingredient: str) -> None:

        self.recipe_name = builder.recipe_name
        self.target_amount = builder.target_amount
        self.recipe = builder.production_chain.get_recipe(builder.recipe_name)
        self.Prod_Rec_List = builder.production_chain.ProdRecipeList(builder.recipe_name)
        self.constraints = constraints
        self.Tech_data = Tech_data
        self.prod_targets = Crack.BrkDwn()

        self.Ext_Ing = ExCall.get_results()
        self.Prod_Ing = PrCall.get_results()

        self.Ext_Rate = {}
        self.Ext_parc_T = {}
        self.Ext_SL = {}
        self.ingredient = ingredient

        self.Prod_Parc_T = {}
        self.Prod_SL = {}
        self.Prod_BecSL = {}
        self.Prod_Rate = {}


        # Set extraction attributes
        for ingredient, data in self.Ext_Ing.items():
            self.Ext_Rate[ingredient] = data['boosted_rate']
            self.Ext_parc_T[ingredient] = next(iter(data['extractors_needed'].values()))
            self.Ext_SL[ingredient] = data['extractor_slots']

        for ingredient, data in self.Prod_Ing.items():

            self.Prod_Parc_T[ingredient] = float(data['Parcels Needed'])
            self.Prod_SL[ingredient] = float(data['Producer_Slots'])
            self.Prod_BecSL[ingredient] = float(data['Beacon_Slots'])
            self.Prod_Rate[ingredient] = float(data['Production_Boost'])

    async def P_targets(self):

        _, produced_ingredients = await self.Crack.ProductBreakDown()
        self.prod_targets = produced_ingredients

    def Ext_Ing_Results(self) -> List[Tuple[str, float]]:

        return [(ingredient, details['boosted_rate']) for ingredient, details in self.Ext_Ing.items()]

    def Prod_Ing_Results(self) -> Dict[str, Dict[str, float]]:

        self.Prod_Ing
        Produced_Results = {}

        for ingredient, data in self.Prod_Ing.items():
            Produced_Results[ingredient] = {
                "Parcels Needed": float(self.Prod_Parc_T),
                "Producer Slots": float(self.Prod_SL),
                "Beacon Slots": float(self.Prod_BecSL),
                "Production Boost": float(self.Prod_Rate)
            }

        return Produced_Results

    def Limitations(self) -> Dict[str, int]:

        return {
            "max_connections": self.constraints.T_con,
            "max_throughput_rate": self.constraints.MaxT_Rate
        }

    def Up_Settings(self) -> Dict[str, float]:

        return {
            "node_out": self.Tech_data.node_out,
            "edge_thr": self.Tech_data.edge_thr,
            "nd_limits": self.Tech_data.nd_limits,
            "tech_tier": self.Tech_data.tech_tier
        }

class Prod_Sat:

    def __init__(self, node_bank: NodeBank) -> None:
        self.node_bank = node_bank
        self.ingredient = self.node_bank.ingredient
        self.Prod_Rec_List = self.node_bank.Prod_Rec_List
        self.Pr_Slots = self.node_bank.Prod_SL
        self.Parcels = self.node_bank.Prod_Parc_T
        self.IngCost = self.ProdInputCost()
        self.P_Cost = self.ParcelCost()
        self.Req_Parcels = self.reqParcels()

    def ProdInputCost(self):

        IngCost = {}
        for product, recipe in self.Prod_Rec_List.items():
            if product not in self.Pr_Slots:
                continue
            slots = self.Pr_Slots[product]
            scaled_recipe = {}
            for ingredient, quantity in recipe.items():
                # Skip "output" ingredient
                if ingredient == 'output':
                    continue
                scaled_recipe[ingredient] = round(quantity * slots)
            IngCost[product] = scaled_recipe
        return IngCost

    def ParcelCost(self):

        input_costs = {}
        for product, quantity in self.Parcels.items():
            if product not in self.IngCost:
                continue
            scaled_costs = {
                ingredient: cost * quantity
                for ingredient, cost in self.IngCost[product].items()
            }
            input_costs[product] = scaled_costs
        return input_costs

    def reqParcels(self):

        R_Parcel = {}

        for product, ingredients in self.P_Cost.items():
            for ingredient, quantity in ingredients.items():

                if ingredient not in self.node_bank.Ext_Rate:
                    continue
                unique_key = f"{product}_{ingredient}"
                R_Parcel[unique_key] = round(quantity / self.node_bank.Ext_Rate[ingredient])

        return R_Parcel

class ProducerNodes:
    def __init__(self,ParcelCost:Prod_Sat,logicgates:Gates) -> None:

        self.logic_gates = logicgates
        self.parcel_cost = ParcelCost
        self.node_bank = ParcelCost.node_bank
        self.ingredient = self.node_bank.ingredient
        self.single = ParcelCost.IngCost
        self.PredicatedCost = ParcelCost.P_Cost
        self.NodeOutRate = 0
        self.InputTotal = 0
        self.Node_List= self.NodeNetwork()
        self.nodes = list(self.node_bank.Prod_Ing)

    def ConLim(self,Target, value):
        if value + Target > self.node_bank.constraints.T_con:
            return value + Target > self.node_bank.constraints.T_con

    def Distribute_Out(self,InputTotal, Num_Out):
            Connection_output =  InputTotal / Num_Out
            return Connection_output

    def create_sub_node(self):
        sub_node_id = len(self.nodes) + 1
        sub_node = ProducerNodes(
            node_id=sub_node_id,
            node_bank=self.node_bank,
            ParcelCost=Prod_Sat(self.node_bank)
        )
        self.nodes.append(sub_node)
        return sub_node

    def add_dependency_counts(self, node_id):
        count_dict = {key: 0 for key in node_id}

        # Iterate through node_id to count occurrences of each dependency
        for product, dependencies in node_id.items():
            for dependency in dependencies.keys():
                if dependency != 'count':
                    count_dict[dependency] = count_dict.get(dependency, 0) + 1

        for product in node_id:
            node_id[product]['count'] = count_dict.get(product, 0)
        return node_id

    def Calculate(self,update_amount):
        factories = math.ceil(update_amount / self.node_bank.constraints.MaxT_Rate)

        distribution = []
        remaining_units = update_amount
        for _ in range(factories):
            if remaining_units >= self.node_bank.constraints.MaxT_Rate:
                distribution.append(self.node_bank.constraints.MaxT_Rate)
                remaining_units -= self.node_bank.constraints.MaxT_Rate
            else:
                distribution.append(remaining_units)
                remaining_units = 0
        return factories, distribution

    def NodeNetwork(self):

        node_id = self.parcel_cost.IngCost
        node_id = self.add_dependency_counts(node_id)
        return node_id

    def build_reverse_tree(self, product=None, prefix="", is_last=True, update_amount=None):

        if product is None:
            product = self.node_bank.recipe_name

        if update_amount is None:
            update_amount = self.node_bank.target_amount
        is_extracted = product in EXTRACTED_RESOURCES

        # Retrieve production or extraction rate
        rate = (
            self.node_bank.Ext_Rate.get(product, 0) if is_extracted
            else self.node_bank.Prod_Rate.get(product, 0)
        )

        # Calculate the number of parcels (factories or extractors) required
        parcels = (update_amount / rate) if rate > 0 else 0
        parcels = int(parcels) + (1 if parcels % 1 > 0 else 0)  # Round up to the nearest whole number

        # Retrieve dependencies for produced items
        dependencies = self.single.get(product, {}) if not is_extracted else {}

        ParcTotal = parcels * rate

        # Build the current node's string representation
        resource_info = ", ".join([f"{key}: {value}" for key, value in dependencies.items() if key != 'count'])
        current_node = (
            f"{prefix}{'└─ ' if is_last else '├─ '}{product} (Total Cost = {update_amount}, "
            f"Rate = {rate}, Parcel's rate = {ParcTotal}, Parcels = {parcels}, Recipe requirements = {{{resource_info}}})\n"
        )

        if is_extracted:
            return current_node, 0

        # Initialize variables to accumulate total production rate across dependencies
        sub_tree_str = ""
        subproducts = [key for key in dependencies.keys() if key != 'count']

        for i, subproduct in enumerate(subproducts):
            # Calculate the true target amount for the dependency
            required_per_instance = dependencies[subproduct]
            true_update_amount = required_per_instance * parcels

            # Update prefix for nested levels
            new_prefix = prefix + ("    " if is_last else "│   ")

            # Recursively build the tree
            sub_tree, _ = self.build_reverse_tree(
                product=subproduct,
                prefix=new_prefix,
                is_last=(i == len(subproducts) - 1),
                update_amount=true_update_amount,
            )
            sub_tree_str += sub_tree
        return current_node + sub_tree_str, 0

