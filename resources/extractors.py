import sys
import os
import math
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from root.data.recipes import Production_Chain

class Extractors:
    TOTAL_SLOTS = 16  # Fixed total slots for extractors and beacons
    EXTRACTED_RESOURCES = [
        'stone', 'coal', 'iron_ore', 'copper_ore', 'quartz', 'oil_barrel',
        'bauxite_ore', 'graphite', 'titanium_ore', 'hafnium_ore', 'cobalt_ore'
    ]

    def __init__(self, product, target_amount, min_yield, beacons_instance):

        self.product = product
        self.target_amount = target_amount
        self.min_yield = min_yield
        self.beacons = beacons_instance  # Store the Beacons instance
        self.production_chain = Production_Chain()
        
        self.extraction_bonus = None
        self.settings = {}
        self.results_log = {}

    def set_beacon_settings_from_data(self, settings):

        self.settings.update(settings)
        self.efficiency_bonus = settings.get('efficiency_bonus', 0)
        self.energy_cost = settings.get('energy_cost', 0)
        self.extractor_beacon_quantity = settings.get('extractor_beacon_quantity', 0)

        
    def set_tech_settings_from_data(self, settings):

        self.settings.update(settings)
        self.extraction_bonus = settings.get('extraction_bonus',)
    

    def calculate_max_output(self):

        # Calculate the number of extractors available
        num_extractors = self.TOTAL_SLOTS - self.extractor_beacon_quantity

        # Step 1: Calculate the output threshold per extractor (base yield * tech bonus)
        output_threshold = self.min_yield * self.extraction_bonus

        # Step 2: Multiply by the number of extractors to get the N_rate (non-boosted rate)
        n_rate = output_threshold * num_extractors

        # Step 3: Calculate the boosted rate by adding efficiency bonus
        boosted_rate = n_rate * (1 + (self.efficiency_bonus / 100))

        # Step 4: Return the max output and store in results log
        self.results_log['max_output'] = boosted_rate
        return boosted_rate

    def find_extracted_resources(self):

        raw_materials, data_tracker = self.breakdown_product(self.product, self.target_amount)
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

    def breakdown_product(self, product, amount):

        # Attempt to retrieve the recipe from the production chain
        recipe = self.production_chain.get_recipe(product)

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
