import sys
import os
import math
from collections import deque, defaultdict
import pandas as pd
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from root.data.recipes import Production_Chain
import argparse

class Extractors:
    TOTAL_SLOTS = 16  # Fixed total slots for extractors and beacons
    EXTRACTED_RESOURCES = [
        'stone', 'coal', 'iron_ore', 'copper_ore', 'quartz', 'oil_barrel',
        'bauxite_ore', 'graphite', 'titanium_ore', 'hafnium_ore', 'cobalt_ore'
    ]

    def __init__(self, product, target_amount, min_yield, beacons_instance):

        self.product = product
        self.target_amount = target_amount
        self.min_yield = min_yield / 100  # Convert percentage to decimal
        self.beacons = beacons_instance  
        self.production_chain = Production_Chain()
        
        self.extraction_bonus = None
        self.settings = {}
        self.results_log = {}

    def set_beacon_settings_from_data(self, settings):
        # Update settings from the passed beacon data
        self.settings.update(settings)
        
        # Retrieve the efficiency bonus per beacon
        single_beacon_bonus = settings.get('efficiency_bonus', 0)  # should be in decimal form (e.g., 0.08 for 8%)
        self.extractor_beacon_quantity = settings.get('extractor_beacon_quantity', 0)

        # Calculate the total efficiency bonus from all beacons
        self.efficiency_bonus = single_beacon_bonus * self.extractor_beacon_quantity
        self.energy_cost = settings.get('energy_cost', 0)
    
    def print_beacon_settings(self):
        self.set_beacon_settings_from_data({
            'efficiency_bonus': self.efficiency_bonus,
            'extractor_beacon_quantity': self.beacons.extractor_beacon_quantity,
            'energy_cost': self.beacons.self.energy_cost
            })
        print(f"[INFO] Set Beacon Settings in Extractors: {self.settings}")
        
    def set_tech_settings_from_data(self, settings):

        self.settings.update(settings)
        self.extraction_bonus = settings.get('extraction_bonus',)
    
    
    def calculate_max_output(self):
        # Calculate the number of extractors available
        num_extractors = self.TOTAL_SLOTS - self.extractor_beacon_quantity
        print(f"[INFO] Number of Extractors: {num_extractors}")

        # Step 1: Calculate the output threshold per extractor (extraction)
        output_threshold = self.min_yield * self.extraction_bonus
        print(f"[INFO] Output Threshold per Extractor: {output_threshold}")

        # Step 2: Calculate the non-boosted rate (n_rate)
        n_rate = output_threshold * num_extractors
        print(f"[INFO] Non-Boosted Rate (N_rate): {n_rate}")

        # Step 3: Calculate the boosted rate using the new formula
        boosted_rate = n_rate * (1 + self.efficiency_bonus)
        print(f"[INFO] Boosted Rate: {boosted_rate}")

        # Step 4: Store the max output in results log and return
        self.results_log['max_output'] = boosted_rate
        return boosted_rate


    def find_extracted_resources(self):

        breakdown_instance = Breakdown(self.production_chain)
        raw_materials, data_tracker = breakdown_instance.breakdown_product(self.product, self.target_amount)
        extracted_resources = {key: value for key, value in raw_materials.items() if key in self.EXTRACTED_RESOURCES}
        self.results_log['extracted_resources'] = extracted_resources
        return extracted_resources

    def calculate_total_extractors_needed(self):
        extracted_resources = self.results_log['extracted_resources']

        extractors_needed = {}
        for material, amount_needed in extracted_resources.items():
            extractors_needed[material] = math.ceil(amount_needed / self.results_log['max_output'])
        self.results_log['extractors_needed'] = extractors_needed
        return extractors_needed

class Breakdown:
    def __init__(self, production_chain):
        self.production_chain = production_chain
        self.EXTRACTED_RESOURCES = {
            'stone', 'coal', 'iron_ore', 'copper_ore', 'quartz', 'oil_barrel',
            'bauxite_ore', 'graphite', 'titanium_ore', 'hafnium_ore', 'cobalt_ore'
        }

    def breakdown_product(self, product, amount):
        # Queue to process recipes iteratively
        processing_queue = deque([(product, amount)])
        raw_materials = defaultdict(float)
        recipe_hierarchy = defaultdict(list)  # Detailed structure for recipe flow

        # Iterative breakdown process with detailed hierarchical tracking
        while processing_queue:
            current_product, current_amount = processing_queue.popleft()
            
            # Round up to ensure whole numbers
            current_amount = int(current_amount)

            # Retrieve recipe details
            recipe = self.production_chain.get_recipe(current_product)
            if not recipe:
                raise KeyError(f"Error: Recipe for '{current_product}' not found.")

            # Calculate number of batches needed (ceiling division)
            output_quantity = recipe.get('output', 1)
            num_batches = -(-current_amount // output_quantity)  # Equivalent to math.ceil(current_amount / output_quantity)

            # Log the recipe and its total batches in the hierarchy
            recipe_hierarchy[current_product].append(f"Producing {current_amount} requires {num_batches} batches")

            for ingredient, quantity in recipe.items():
                if ingredient == 'output':
                    continue

                total_quantity_needed = quantity * num_batches
                
                if ingredient in self.EXTRACTED_RESOURCES:
                    raw_materials[ingredient] += total_quantity_needed
                    recipe_hierarchy[current_product].append(f"{total_quantity_needed} of {ingredient} (raw)")
                else:
                    # Add sub-product to the queue for further breakdown
                    processing_queue.append((ingredient, total_quantity_needed))
                    recipe_hierarchy[current_product].append(f"{total_quantity_needed} of {ingredient}")

        return dict(raw_materials), dict(recipe_hierarchy)

def calculate_and_display_breakdown(product: str, amount: int):
    # Create an instance of the Production_Chain class
    production_chain = Production_Chain()

    # Create an instance of the Breakdown class
    breakdown_instance = Breakdown(production_chain)

    # Get the raw materials and recipe hierarchy for the product
    raw_materials, recipe_hierarchy = breakdown_instance.breakdown_product(product, amount)

    # Convert the recipe hierarchy to a more readable format for visualization
    hierarchy_list = [
        {"Recipe": recipe, "Details": " -> ".join(steps)}
        for recipe, steps in recipe_hierarchy.items()
    ]

    # Create a DataFrame for better visualization
    hierarchy_df = pd.DataFrame(hierarchy_list)

    # Display the hierarchical recipe breakdown to the user
    display_dataframe_to_user(f"Hierarchical Recipe Breakdown for {amount} {product}", hierarchy_df)


def display_dataframe_to_user(title: str, dataframe: pd.DataFrame) -> None:
        """
        Display a DataFrame to the user with a title.
        
        Parameters:
        - title (str): The title to display before showing the DataFrame.
        - dataframe (pd.DataFrame): The DataFrame to be displayed.
        """
        print(f"\n{title}\n{'=' * len(title)}")
        print(dataframe.to_string(index=False))
