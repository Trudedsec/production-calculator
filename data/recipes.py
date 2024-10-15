#recipes.py
import math
from functools import lru_cache

class Production_Chain:
    def __init__(self):
        
        self.production_chain = {
            'iron_ore': {'output': 1},
            'copper_ore': {'output': 1},
            'coal': {'output': 1},
            'titanium_ore': {'output': 1},
            'stone': {'output': 1},
            'oil_barrel': {'output': 1},
            'quartz': {'output': 1},
            'bauxite_ore': {'output': 1},
            'hafnium_ore': {'output': 1},
            'graphite': {'output': 1},
            'iron_plates': {'iron_ore': 2, 'coal': 0.2, 'output': 1},
            'copper_plates': {'copper_ore': 2, 'coal': 0.2, 'output': 1},
            'hg_copper_plates': {'copper_ore': 10, 'coal': 2, 'oxygen': 0.5, 'output': 1},
            'bricks': {'stone': 2, 'coal': 0.2, 'output': 1},
            'coal_ash': {'coal': 4, 'output': 0.5},
            'gears': {'iron_plates': 1, 'output': 2},
            'steel': {'iron_plates': 5, 'output': 1},
            'plastics': {'petroleum_barrel': 1, 'coal': 0.5, 'output': 3},
            'petroleum_barrel': {'oil_barrel': 10, 'output': 1},
            'silicon': {'quartz': 3, 'coal': 0.25, 'output': 1},
            'copper_cables': {'copper_plates': 1, 'output': 2},
            'hg_copper_cables': {'hg_copper_plates': 1, 'output': 2},
            'batteries': {'iron_plates': 1, 'copper_plates': 1, 'sulfur': 2, 'output': 1},
            'germanium': {'coal_ash': 0.2, 'output': 0.2},
            'silicon_dioxide': {'silicon': 1, 'oxygen': 2, 'output': 1},
            'oxygen': {'output': 1},
            'sulfur': {'petroleum_barrel': 1, 'output': 2},
            'aluminum': {'bauxite_ore': 2, 'coal': 1, 'oxygen': 0.5, 'output': 1},
            'low_k_dielectric': {'silicon_dioxide': 1, 'graphene': 2, 'output': 1},
            'phenolic_resin': {'petroleum_barrel': 1, 'coal': 4, 'coal_ash': 2, 'output': 1},
            'graphene': {'graphite': 2, 'coal_ash': 0.2, 'output': 1},
            'high_k_dielectric': {'hafnium_plate': 1, 'low_k_dielectric': 1, 'sulfur': 2, 'output': 1},
            'heat_sink': {'hg_copper_plates': 2, 'aluminum': 3, 'output': 4},
            'silicon_germanium': {'silicon': 1, 'germanium': 1, 'output': 2},
            'ap_material': {'hg_copper_plates': 1, 'phenolic_resin': 1, 'quartz': 1, 'output': 1},
            'nanowires': {'hafnium_plate': 1, 'silicon_germanium': 1, 'oxygen': 1, 'graphene': 1.5, 'output': 1},
            'germanium_sulfide': {'germanium': 2, 'sulfur': 2, 'output': 1},
            'metal_gate': {'hg_copper_plates': 1, 'hg_copper_cables': 5, 'heat_sink': 3, 'ap_material': 2, 'nanowires': 2, 'germanium_sulfide': 3, 'output': 1},
            'gen1_chip': {'silicon': 2, 'copper_cables': 3, 'output': 1},
            'gen2_chip': {'silicon_dioxide': 1, 'copper_cables': 5, 'aluminum': 1, 'output': 1},
            'gen3_chip': {'low_k_dielectric': 1, 'copper_cables': 7, 'aluminum': 3, 'phenolic_resin': 1, 'output': 1},
            'gen4_chip': {'high_k_dielectric': 1, 'hg_copper_cables': 3, 'heat_sink': 1, 'phenolic_resin': 1, 'silicon_germanium': 1, 'output': 1},
            'gen5_chip': {'metal_gate': 1, 'hg_copper_cables': 5, 'heat_sink': 3, 'ap_material': 2, 'nanowires': 2, 'germanium_sulfide': 3, 'output': 1},
            'fuel_cell': {'coal': 10, 'petroleum_barrel': 10, 'output': 1},
            'light_density_structures': {'copper_plates': 20, 'plastics': 5, 'steel': 2, 'output': 1},
            'rocket_control_units': {'gen5_chip': 1, 'gen4_chip': 5, 'gen3_chip': 10, 'gen2_chip': 25, 'gen1_chip': 50, 'output': 1},
            'rocket_parts': {'fuel_cell': 4, 'light_density_structures': 4, 'rocket_control_units': 4, 'output': 1},
            'hafnium_plate': {'hafnium_ore': 3, 'coal_ash': 0.6, 'oxygen': 0.2, 'output': 1},
            'satellite': {'copper_plates': 300, 'iron_plates': 180, 'plastics': 300, 'gen5_chip': 100, 'fuel_cell': 50, 'steel': 300, 'output': 1},
            'red_science': {'gears': 0.5, 'output': 1},
            'green_science': {'copper_cables': 12, 'bricks': 4, 'output': 1},
            'blue_science': {'silicon': 8, 'gen1_chip': 4, 'output': 1},
            'purple_science': {'sulfur': 20, 'gen4_chip': 4, 'output': 1},
            'yellow_science': {'gen3_chip': 2, 'gen2_chip': 4, 'sulfur': 8, 'output': 1},
            'white_science': {'satellite': 1, 'rocket_parts': 100, 'output': 400},
            'titanium_plate': {'titanium_ore': 4, 'coal': 2, 'oxygen': 1, 'output': 1},
            'drone': {'gen1_chip': 1, 'gen2_chip': 1, 'copper_cables': 8, 'gears': 2, 'output': 1},
        }
        self.precomputed_recipes = self._Storage()

    def get_recipe(self, recipe_name):
        if recipe_name not in self.production_chain:
            raise ValueError(f"Recipe '{recipe_name}' not found in the production chain.")
        return self.production_chain[recipe_name]

    def calculate_total_input(self, recipe_name, multiplier=1):
        recipe = self.get_recipe(recipe_name)

        # Applying nuanced logic for complex, multi-stage recipes
        total_input = sum(
            self._Storage(key, val * multiplier) 
            for key, val in recipe.items() if key != 'output'
        )
        
        return total_input
    
    @lru_cache(maxsize=None)
    def _Storage(self, material, amount):
        if material in self.production_chain:
            nested_recipe = self.get_recipe(material)
            nested_input = sum(
                self._Storage(key, val * amount)
                for key, val in nested_recipe.items() if key != 'output'
            )
            return nested_input
        return amount

    def calculate_output(self, recipe_name, multiplier=1):
        recipe = self.get_recipe(recipe_name)
        
        # Output is now directly proportional to the multiplier, no decay effect
        base_output = recipe.get('output', 0)
        return base_output * multiplier
