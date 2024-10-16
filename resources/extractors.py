import sys
import os
import math
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from root.data.recipes import Production_Chain
from root.resources.beacons import Beacons
from root.data.upgrades import TechUpgrades

class Extractors:
    EXTRACTED_RESOURCES = [
        'stone', 'coal', 'iron_ore', 'copper_ore', 'quartz', 'oil_barrel',
        'bauxite_ore', 'graphite', 'titanium_ore', 'hafnium_ore' ,'cobalt_ore'
    ]
    
    TOTAL_SLOTS = 16  # Fixed total slots for extractors and beacons
    
    def __init__(self, product, target_amount, min_yield):
        """
        Initializes the Extractor class with product, target amount, and base yield.
        """
        self.product = product
        self.target_amount = target_amount
        self.min_yield = min_yield
        
        # Initialize the production chain to access the recipes
        self.production_chain = Production_Chain()
        
        # These will be populated by data from the Beacons and TechUpgrades modules
        self.beacon_type = None
        self.beacon_tier = None
        self.efficiency_bonus = None
        self.consumption_penalty = None
        self.energy_cost = None
        self.num_beacons = 0
        
        self.extraction_tech_level = None
        self.extraction_bonus = None
        self.node_output_multiplier = None
        self.edge_throughput_limit = None

    def set_beacon_settings(self, beacon_type, beacon_tier, efficiency_bonus, consumption_penalty, energy_cost, num_beacons):
        """
        Sets the beacon-related settings for the extractors.
        This data comes from the Beacons module.
        """
        if num_beacons < 0 or num_beacons > 15:
            raise ValueError("Number of beacons must be between 0 and 15.")
        
        if self.TOTAL_SLOTS - num_beacons < 1:
            raise ValueError("At least one slot must be allocated for extractors. Reduce the number of beacons.")
        
        self.beacon_type = beacon_type
        self.beacon_tier = beacon_tier
        self.efficiency_bonus = efficiency_bonus
        self.consumption_penalty = consumption_penalty
        self.energy_cost = energy_cost
        self.num_beacons = num_beacons

    def set_tech_settings(self, extraction_tech_level, extraction_bonus, node_output_multiplier, edge_throughput_limit):
        """
        Sets the tech-related settings for the extractors.
        This data comes from the TechUpgrades module.
        """
        self.extraction_tech_level = extraction_tech_level
        self.extraction_bonus = extraction_bonus
        self.node_output_multiplier = node_output_multiplier
        self.edge_throughput_limit = edge_throughput_limit

    def calculate_max_output(self):
        """
        Calculates the max output of the extractors based on the current settings.
        Assumes the remaining slots after beacons are filled with extractors.
        """
        # Ensure the tech settings have been properly initialized
        if self.extraction_bonus is None:
            raise ValueError("Extraction bonus is not set. Ensure `set_tech_settings` is called before this method.")
        
        if self.efficiency_bonus is None:
            raise ValueError("Efficiency bonus is not set. Ensure `set_beacon_settings` is called before this method.")
        
        # Rule: Minimum of 1 extractor must be present
        num_extractors = self.TOTAL_SLOTS - self.num_beacons
        if num_extractors < 1:
            raise ValueError("There must be at least 1 extractor. Adjust the number of beacons.")

        # Step 1: Calculate the output threshold per extractor (base yield * tech bonus)
        output_threshold = self.min_yield * self.extraction_bonus

        # Step 2: Multiply by the number of extractors to get the max output threshold
        max_output_threshold = output_threshold * num_extractors

        # Step 3: Calculate the beacon boost (1 + (efficiency bonus * number of beacons))
        beacon_boost = 1 + (self.efficiency_bonus / 100) * self.num_beacons

        # Step 4: Apply the beacon boost to the max output threshold
        final_max_output = max_output_threshold * beacon_boost
        
        return final_max_output

    def calculate_total_extractors_needed(self):
        """
        Calculates the total number of extractors required for the target product.
        If the product is not an extracted resource, break it down until all raw extracted resources are found.
        Also tracks which recipe the resources belong to.
        """
        # Recursively break down the product and its components
        total_materials, data_tracker = self.breakdown_product(self.product, self.target_amount)

        extractors_needed = {}

        # Calculate extractors needed for the raw materials that are in the extracted resources list
        for material, amount_needed in total_materials.items():
            if material in self.EXTRACTED_RESOURCES:
                extractors_needed[material] = self.calculate_required_extractors(material, amount_needed)

        return extractors_needed, data_tracker

    def calculate_required_extractors(self, material, amount_needed):
        """
        Calculates how many extractors are needed to produce the required amount of a given material.
        """
        extractors_needed = amount_needed / self.min_yield
        return math.ceil(extractors_needed)

    def breakdown_product(self, product, amount):
        """
        Recursively breaks down a product into its raw materials.
        If the product is not an extracted resource, the recipe is broken down into its components.
        Returns a dictionary of raw extracted resources needed and a tracking log of where they are used.
        """
        # Attempt to retrieve the recipe from the production chain
        recipe = self.production_chain.get_recipe(product)

        if not recipe:
            raise ValueError(f"No recipe found for {product}")

        raw_materials = {}
        data_tracker = {}

        # Loop through the recipe ingredients
        for ingredient, quantity in recipe.items():
            if ingredient == 'output':
                continue

            total_quantity_needed = quantity * amount

            if ingredient in self.EXTRACTED_RESOURCES:
                if ingredient in raw_materials:
                    raw_materials[ingredient] += total_quantity_needed
                else:
                    raw_materials[ingredient] = total_quantity_needed

                # Track which recipe this resource is part of
                if ingredient not in data_tracker:
                    data_tracker[ingredient] = []
                data_tracker[ingredient].append(f"Used in {product} for {total_quantity_needed}")

            else:
                # Recursively break down non-extracted resources
                sub_materials, sub_tracker = self.breakdown_product(ingredient, total_quantity_needed)
                # Add sub-materials to the raw materials dictionary
                for sub_material, sub_quantity in sub_materials.items():
                    if sub_material in raw_materials:
                        raw_materials[sub_material] += sub_quantity
                    else:
                        raw_materials[sub_material] = sub_quantity

                    # Add tracking info
                    if sub_material not in data_tracker:
                        data_tracker[sub_material] = []
                    data_tracker[sub_material].append(f"Used in {ingredient} for {sub_quantity} (as part of {product})")

                # Merge the sub-trackers into the main tracker
                for sub_material, tracker_info in sub_tracker.items():
                    if sub_material not in data_tracker:
                        data_tracker[sub_material] = tracker_info
                    else:
                        data_tracker[sub_material].extend(tracker_info)

        return raw_materials, data_tracker
