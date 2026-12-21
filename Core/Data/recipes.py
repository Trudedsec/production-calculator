from Core.Data.modes import EMPIRE, INFINITE, find_mode
from Core.errors import RecipeNotFound, lookup

# COMPLEXITY_0: Extracted Resources
EXTRACTED_RESOURCES = [
    'stone', 'coal', 'iron_ore', 'copper_ore', 'quartz', 'oil_barrel', 'oxygen',
    'bauxite_ore', 'graphite', 'titanium_ore', 'hafnium_ore', 'cobalt_ore',
]

# INFO: Recipe keys that aren't ingredients.
RECIPE_TAGS = {'output', 'Yield', 'Energy', 'Byproduct', 'Build'}


def ingredients_of(recipe):
    return {name: qty for name, qty in recipe.items() if name not in RECIPE_TAGS}


# INFO: Recipes only Infinite has, or makes differently.
INFINITE_RECIPES = {
    # COMPLEXITY_1: Direct Processing
    'petroleum_barrel': {'oil_barrel': 10, 'output': 1, 'Byproduct': {'sulfur': 1}, 'Energy': 3, 'Build': {'steel': 250, 'gears': 250, 'gen1_chip': 75}},

    # COMPLEXITY_2: Intermediate Products
    'insulated_wire': {'copper_cables': 2, 'plastics': 1, 'output': 4, 'Energy': 2, 'Build': {'steel': 500, 'gears': 500, 'gen1_chip': 200}},
    'electrolyte': {'sulfur': 6, 'plastics': 2, 'output': 6, 'Energy': 2, 'Build': {'steel': 500, 'gears': 500, 'gen1_chip': 200}},
    'batteries': {'copper_plates': 1, 'iron_plates': 1, 'electrolyte': 6, 'output': 2, 'Energy': 6, 'Build': {'steel': 500, 'bricks': 500, 'gen1_chip': 500}},
    'hg_copper_ore': {'copper_ore': 1, 'sulfur': 1, 'output': 1, 'Energy': 8, 'Build': {'steel': 1500, 'bricks': 1500, 'gen2_chip': 500}},
    'hg_copper_plates': {'hg_copper_ore': 1, 'output': 1, 'Energy': 8, 'Build': {'steel': 1500, 'bricks': 1500, 'gen2_chip': 500}},
    'heat_sink': {'aluminum': 4, 'output': 8, 'Energy': 8, 'Build': {'steel': 2500, 'bricks': 2500, 'gen3_chip': 1000}},

    # COMPLEXITY_3: Advanced Intermediate Products
    'gate_array': {'metal_gate': 1, 'nanowires': 2, 'germanium_sulfide': 3, 'output': 2, 'Energy': 8, 'Build': {'steel': 2500, 'bricks': 2500, 'gen4_chip': 1000}},
    'circuit_board': {'insulated_wire': 2, 'plastics': 2, 'output': 12, 'Energy': 6, 'Build': {'steel': 500, 'bricks': 500, 'gen1_chip': 500}},
    'relay': {'circuit_board': 12, 'copper_cables': 2, 'output': 12, 'Energy': 6, 'Build': {'steel': 500, 'bricks': 500, 'gen1_chip': 500}},
    'servo': {'relay': 6, 'output': 2, 'Energy': 6, 'Build': {'steel': 500, 'bricks': 500, 'gen1_chip': 500}},

    # COMPLEXITY_4: Chips and Specialized Components
    'gen1_chip': {'silicon': 2, 'copper_cables': 3, 'output': 6, 'Energy': 8, 'Build': {'steel': 350, 'bricks': 350}},
    'gen2_chip': {'silicon_dioxide': 1, 'insulated_wire': 5, 'aluminum': 1, 'output': 1, 'Energy': 8, 'Build': {'steel': 250, 'bricks': 500, 'gen1_chip': 250, 'aluminum': 500}},
    'gen3_chip': {'low_k_dielectric': 1, 'insulated_wire': 7, 'aluminum': 3, 'phenolic_resin': 1, 'output': 2, 'Energy': 8, 'Build': {'steel': 1500, 'bricks': 1500, 'gen2_chip': 1000}},
    'gen4_chip': {'high_k_dielectric': 1, 'hg_copper_cables': 3, 'heat_sink': 1, 'phenolic_resin': 1, 'silicon_germanium': 1, 'output': 2, 'Energy': 8, 'Build': {'steel': 2500, 'bricks': 2500, 'gen3_chip': 1000}},
    'gen5_chip': {'gate_array': 2, 'hg_copper_cables': 5, 'heat_sink': 3, 'ap_material': 2, 'output': 2, 'Energy': 32, 'Build': {'steel': 5000, 'bricks': 5000, 'gen4_chip': 2500}},

    # COMPLEXITY_5: High-Level Assemblies and Final Products
    'rocket_control_units': {'gen5_chip': 1, 'gen4_chip': 4, 'gen3_chip': 12, 'gen2_chip': 30, 'gen1_chip': 60, 'output': 1, 'Energy': 6, 'Build': {'steel': 5000, 'bricks': 5000, 'gen5_chip': 500}},
    'satellite': {'copper_plates': 300, 'plastics': 300, 'gen5_chip': 100, 'fuel_cell': 50, 'steel': 360, 'output': 1, 'Energy': 20, 'Build': {'steel': 5000, 'bricks': 5000, 'gen5_chip': 500}},

    # COMPLEXITY_6: Science Packs
    'red_science': {'gears': 0.5, 'output': 1.6, 'Energy': 3, 'Build': {'gears': 25, 'bricks': 25}},
    'green_science': {'copper_cables': 14, 'bricks': 4, 'output': 16, 'Energy': 3, 'Build': {'steel': 180, 'bricks': 160}},
    'blue_science': {'silicon': 8, 'gen1_chip': 12, 'output': 16, 'Energy': 3, 'Build': {'gen1_chip': 250, 'steel': 250, 'bricks': 250}},
    'purple_science': {'sulfur': 20, 'gen2_chip': 4, 'output': 16, 'Energy': 3, 'Build': {'gen2_chip': 250, 'steel': 250, 'bricks': 250}},
    'yellow_science': {'gen3_chip': 2, 'gen2_chip': 4, 'sulfur': 8, 'output': 16, 'Energy': 3, 'Build': {'gen3_chip': 250, 'steel': 250, 'bricks': 250}},
    'white_science': {'satellite': 1, 'rocket_parts': 100, 'output': 6400, 'Energy': 16, 'Build': {'steel': 5000, 'bricks': 5000, 'gen5_chip': 500}},
    'dark_science': {'red_science': 16, 'green_science': 16, 'blue_science': 16, 'purple_science': 16, 'yellow_science': 16, 'white_science': 16, 'output': 16, 'Energy': 6, 'Build': {'steel': 1000, 'bricks': 1000, 'gen4_chip': 500, 'gen5_chip': 250}},

    # COMPLEXITY_SPECIAL: Additives
    'drone': {'gen2_chip': 1, 'servo': 1, 'gears': 4, 'output': 1, 'Energy': 16, 'Build': {'steel': 150, 'bricks': 150}},
}


# INFO: Every recipe Factory Empire has.
BASE_RECIPES = {
    # COMPLEXITY_0: Level 0 Resources
    'iron_ore': {'output': 1, 'Energy': 1, 'Build': {'iron_plates': 10, 'bricks': 10}},
    'copper_ore': {'output': 1, 'Energy': 1, 'Build': {'iron_plates': 10, 'bricks': 10}},
    'coal': {'output': 1, 'Energy': 1, 'Build': {'iron_plates': 10, 'bricks': 10}},
    'titanium_ore': {'output': 1, 'Energy': 8, 'Build': {'steel': 500, 'bricks': 500, 'gen3_chip': 500}},
    'cobalt_ore': {'output': 1, 'Energy': 8, 'Build': {'steel': 500, 'bricks': 500, 'gen3_chip': 500}},
    'stone': {'output': 1, 'Energy': 1, 'Build': {'iron_plates': 10, 'bricks': 10}},
    'oil_barrel': {'output': 1, 'Energy': 2, 'Build': {'steel': 250, 'gears': 250, 'gen1_chip': 75}},
    'quartz': {'output': 1, 'Energy': 8, 'Build': {'steel': 75, 'bricks': 250}},
    'bauxite_ore': {'output': 1, 'Energy': 8, 'Build': {'steel': 150, 'bricks': 250}},
    'hafnium_ore': {'output': 1, 'Energy': 8, 'Build': {'steel': 500, 'bricks': 500, 'gen3_chip': 150}},
    'oxygen': {'output': .5, 'Yield': False, 'Energy': 8, 'Build': {'steel': 150, 'bricks': 150, 'gen1_chip': 50}},
    'graphite': {'output': 1, 'Energy': 8, 'Build': {'steel': 500, 'bricks': 500, 'gen2_chip': 150}},

    # COMPLEXITY_1: Direct Processing
    'iron_plates': {'iron_ore': 2, 'coal': 0.2, 'output': 1, 'Energy': 0, 'Build': {'bricks': 10}},
    'copper_plates': {'copper_ore': 2, 'coal': 0.2, 'output': 1, 'Energy': 0, 'Build': {'bricks': 15}},
    'hg_copper_plates': {'copper_ore': 10, 'coal': 2, 'oxygen': 0.5, 'output': 1, 'Energy': 8, 'Build': {'steel': 1500, 'bricks': 1500, 'gen2_chip': 500}},
    'bricks': {'stone': 2, 'coal': 0.1, 'output': 1, 'Energy': 0, 'Build': {'stone': 10}},
    'coal_ash': {'coal': 4, 'output': 0.5, 'Energy': 4, 'Build': {'iron_plates': 2500, 'bricks': 2500}},
    'petroleum_barrel': {'oil_barrel': 10, 'output': 1, 'Energy': 3, 'Build': {'steel': 250, 'gears': 250, 'gen1_chip': 75}},
    'silicon': {'quartz': 3, 'coal': 0.25, 'output': 1, 'Energy': 8, 'Build': {'steel': 75, 'bricks': 150}},
    'sulfur': {'petroleum_barrel': 1, 'output': 2, 'Energy': 2, 'Build': {'steel': 500, 'gears': 500, 'gen1_chip': 200}},
    'aluminum': {'bauxite_ore': 2, 'coal': 1, 'oxygen': 0.5, 'output': 1, 'Energy': 8, 'Build': {'steel': 250, 'bricks': 150}},
    'hafnium_plate': {'hafnium_ore': 3, 'coal': 0.6, 'oxygen': 0.2, 'output': 1, 'Energy': 8, 'Build': {'steel': 1500, 'bricks': 1500, 'gen3_chip': 1000}},
    'graphene': {'graphite': 2, 'coal_ash': 0.2, 'output': 1, 'Energy': 8, 'Build': {'steel': 5000, 'bricks': 5000, 'gen2_chip': 800}},
    'titanium_plate': {'titanium_ore': 4, 'coal': 2, 'oxygen': 1, 'output': 1, 'Energy': 32, 'Build': {'steel': 1500, 'bricks': 1500, 'gen3_chip': 500}},
    'cobalt_plate': {'cobalt_ore': 3, 'coal': 2.5, 'oxygen': 1, 'output': 1, 'Energy': 32, 'Build': {'steel': 1500, 'bricks': 1500, 'gen3_chip': 500}},

    # COMPLEXITY_2: Intermediate Products
    'gears': {'iron_plates': 1, 'output': 2, 'Energy': 2, 'Build': {'iron_plates': 5, 'bricks': 15}},
    'steel': {'iron_plates': 5, 'output': 1, 'Energy': 3, 'Build': {'iron_plates': 100, 'bricks': 400}},
    'plastics': {'petroleum_barrel': 1, 'coal': 0.5, 'output': 3, 'Energy': 2, 'Build': {'steel': 500, 'gears': 500, 'gen1_chip': 200}},
    'copper_cables': {'copper_plates': 1, 'output': 2, 'Energy': 2, 'Build': {'gears': 20, 'bricks': 30}},
    'hg_copper_cables': {'hg_copper_plates': 1, 'output': 2, 'Energy': 8, 'Build': {'steel': 2500, 'bricks': 2500, 'gen3_chip': 1000}},
    'batteries': {'iron_plates': 1, 'copper_plates': 1, 'sulfur': 2, 'output': 1, 'Energy': 6, 'Build': {'steel': 500, 'bricks': 500, 'gen1_chip': 500}},
    'germanium': {'coal_ash': 0.2, 'output': 0.2, 'Energy': 8, 'Build': {'steel': 500, 'bricks': 500, 'gen2_chip': 250}},
    'silicon_dioxide': {'silicon': 1, 'oxygen': 2, 'output': 1, 'Energy': 8, 'Build': {'steel': 250, 'bricks': 1000, 'gen1_chip': 500}},
    'low_k_dielectric': {'silicon_dioxide': 1, 'graphene': 2, 'output': 1, 'Energy': 8, 'Build': {'steel': 1000, 'bricks': 1000, 'gen2_chip': 1000}},
    'phenolic_resin': {'petroleum_barrel': 1, 'coal': 4, 'coal_ash': 2, 'output': 1, 'Energy': 8, 'Build': {'steel': 1000, 'bricks': 1000, 'gen1_chip': 500}},
    'heat_sink': {'hg_copper_plates': 2, 'aluminum': 3, 'output': 4, 'Energy': 8, 'Build': {'steel': 2500, 'bricks': 2500, 'gen3_chip': 1000}},
    'silicon_germanium': {'silicon': 1, 'germanium': 1, 'output': 2, 'Energy': 8, 'Build': {'steel': 500, 'bricks': 500, 'gen3_chip': 250}},
    'ap_material': {'hg_copper_plates': 1, 'phenolic_resin': 1, 'quartz': 1, 'output': 1, 'Energy': 16, 'Build': {'steel': 5000, 'bricks': 5000, 'gen4_chip': 800}},
    'germanium_sulfide': {'germanium': 2, 'sulfur': 2, 'output': 1, 'Energy': 32, 'Build': {'steel': 5000, 'bricks': 5000, 'gen4_chip': 800}},

    # COMPLEXITY_3: Advanced Intermediate Products
    'nanowires': {'hafnium_plate': 1, 'silicon_germanium': 1, 'oxygen': 1, 'graphene': 1.5, 'output': 1, 'Energy': 8, 'Build': {'steel': 5000, 'bricks': 5000, 'gen4_chip': 800}},
    'high_k_dielectric': {'hafnium_plate': 1, 'low_k_dielectric': 1, 'sulfur': 2, 'output': 1, 'Energy': 8, 'Build': {'steel': 2500, 'bricks': 2500, 'gen3_chip': 1000}},
    'metal_gate': {'high_k_dielectric': 1, 'titanium_plate': 16, 'cobalt_plate': 16, 'output': 1, 'Energy': 8, 'Build': {'steel': 2500, 'bricks': 2500, 'gen4_chip': 1000}},

    # COMPLEXITY_4: Chips and Specialized Components
    'gen1_chip': {'silicon': 2, 'copper_cables': 3, 'output': 1, 'Energy': 8, 'Build': {'steel': 350, 'bricks': 350}},
    'gen2_chip': {'silicon_dioxide': 1, 'copper_cables': 5, 'aluminum': 1, 'output': 1, 'Energy': 8, 'Build': {'steel': 250, 'bricks': 500, 'gen1_chip': 250, 'aluminum': 500}},
    'gen3_chip': {'low_k_dielectric': 1, 'copper_cables': 7, 'aluminum': 3, 'phenolic_resin': 1, 'output': 2, 'Energy': 8, 'Build': {'steel': 1500, 'bricks': 1500, 'gen2_chip': 1000}},
    'gen4_chip': {'high_k_dielectric': 1, 'hg_copper_cables': 3, 'heat_sink': 1, 'phenolic_resin': 1, 'silicon_germanium': 1, 'output': 1, 'Energy': 8, 'Build': {'steel': 2500, 'bricks': 2500, 'gen3_chip': 1000}},
    'gen5_chip': {'metal_gate': 1, 'hg_copper_cables': 5, 'heat_sink': 3, 'ap_material': 2, 'nanowires': 2, 'germanium_sulfide': 3, 'output': 1, 'Energy': 32, 'Build': {'steel': 5000, 'bricks': 5000, 'gen4_chip': 2500}},
    'fuel_cell': {'coal': 10, 'petroleum_barrel': 10, 'output': 1, 'Energy': 6, 'Build': {'steel': 5000, 'bricks': 5000, 'gen5_chip': 500}},

    # COMPLEXITY_5: High-Level Assemblies and Final Products
    'light_density_structures': {'copper_plates': 20, 'plastics': 5, 'steel': 2, 'output': 1, 'Energy': 6, 'Build': {'steel': 5000, 'bricks': 5000, 'gen5_chip': 500}},
    'rocket_control_units': {'gen5_chip': 1, 'gen4_chip': 5, 'gen3_chip': 10, 'gen2_chip': 25, 'gen1_chip': 50, 'output': 1, 'Energy': 6, 'Build': {'steel': 5000, 'bricks': 5000, 'gen5_chip': 500}},
    'rocket_parts': {'fuel_cell': 4, 'light_density_structures': 4, 'rocket_control_units': 4, 'output': 1, 'Energy': 20, 'Build': {'steel': 5000, 'bricks': 5000, 'gen5_chip': 500}},
    'satellite': {'copper_plates': 300, 'iron_plates': 180, 'plastics': 300, 'gen5_chip': 100, 'fuel_cell': 50, 'steel': 300, 'output': 1, 'Energy': 20, 'Build': {'steel': 5000, 'bricks': 5000, 'gen5_chip': 500}},

    # COMPLEXITY_6: Science Packs
    'red_science': {'gears': 0.5, 'output': 0.1, 'Energy': 3, 'Build': {'gears': 25, 'bricks': 25}},
    'green_science': {'copper_cables': 14, 'bricks': 4, 'output': 1, 'Energy': 3, 'Build': {'steel': 180, 'bricks': 160}},
    'blue_science': {'silicon': 8, 'gen1_chip': 4, 'output': 1, 'Energy': 3, 'Build': {'gen1_chip': 250, 'steel': 250, 'bricks': 250}},
    'purple_science': {'sulfur': 20, 'gen2_chip': 4, 'output': 1, 'Energy': 3, 'Build': {'gen2_chip': 250, 'steel': 250, 'bricks': 250}},
    'yellow_science': {'gen3_chip': 2, 'gen2_chip': 4, 'sulfur': 8, 'output': 1, 'Energy': 3, 'Build': {'gen3_chip': 250, 'steel': 250, 'bricks': 250}},
    'white_science': {'satellite': 1, 'rocket_parts': 100, 'output': 400, 'Energy': 16, 'Build': {'steel': 5000, 'bricks': 5000, 'gen5_chip': 500}},

    # COMPLEXITY_SPECIAL: Additives
    'drone': {'gen1_chip': 1, 'gen2_chip': 1, 'copper_cables': 8, 'gears': 2, 'output': 1, 'Energy': 16, 'Build': {'steel': 150, 'bricks': 150}},
}


class Production_Chain:
    def __init__(self, mode=EMPIRE):
        self.mode = find_mode(mode).name
        self.production_chain = {**BASE_RECIPES, **(INFINITE_RECIPES if self.mode == INFINITE else {})}
        self.extracted_resources = {name for name, recipe in self.production_chain.items() if not ingredients_of(recipe)}

    COMPLEXITY_UNKNOWN = "UNKNOWN"
    COMPLEXITY_0 = "COMPLEXITY_0"
    COMPLEXITY_1 = "COMPLEXITY_1"
    COMPLEXITY_2 = "COMPLEXITY_2"
    COMPLEXITY_3 = "COMPLEXITY_3"
    COMPLEXITY_4 = "COMPLEXITY_4"
    COMPLEXITY_5 = "COMPLEXITY_5"
    COMPLEXITY_6 = "COMPLEXITY_6"
    COMPLEXITY_SPECIAL = "COMPLEXITY_SPECIAL"

#INFO: FINDS RECIPE BY COMPLEXITY LEVEL
    def categorize_recipe(self, recipe_name):
        recipe = self.production_chain.get(recipe_name)
        if not recipe:
            return self.COMPLEXITY_UNKNOWN

        ingredients = list(ingredients_of(recipe))
        if not ingredients:
            return self.COMPLEXITY_0

        if all(ingredient in self.extracted_resources for ingredient in ingredients):
            return self.COMPLEXITY_1

        if any(ingredient in self.extracted_resources for ingredient in ingredients):
            return self.COMPLEXITY_2

        intermediate_complexities = [self.categorize_recipe(ingredient) for ingredient in ingredients]

        complexity_hierarchy = [
            self.COMPLEXITY_1,
            self.COMPLEXITY_2,
            self.COMPLEXITY_3,
            self.COMPLEXITY_4,
            self.COMPLEXITY_5,
            self.COMPLEXITY_6
        ]

        for complexity in reversed(complexity_hierarchy):
            if any(comp == complexity for comp in intermediate_complexities):
                return complexity

        return self.COMPLEXITY_SPECIAL


#INFO: RETURNS 1 RECIPE CALL
    def get_recipe(self, recipe_name):
        return lookup(self.production_chain, recipe_name, "recipe", RecipeNotFound)


#INFO: GETS ALL RECIPES BY COMPLEXITY LEVEL
    def get_all_recipes_by_complexity(self, complexity_level):
        return {
            name: details
            for name, details in self.production_chain.items()
            if self.categorize_recipe(name) == complexity_level
        }


#INFO: GETS PRODUCED RECIPE LIST
    def ProdRecipeList(self, product: str):
        return self.CombinedRecipeList(product)[0]


#INFO: GETS EXTRACTED
    def ExtRecipeList(self, product: str):
        return {product: self.get_recipe(product), **self.CombinedRecipeList(product)[1]}


#INFO: GETS BOTH RECIPE LISTS AS ONE
    def CombinedRecipeList(self, product: str):
        Precipes, Erecipes = {}, {}
        to_visit = [product]
        while to_visit:
            item = to_visit.pop()
            recipe = self.get_recipe(item)
            if item in self.extracted_resources:
                Erecipes[item] = recipe
            if item not in Precipes and (item == product or item not in self.extracted_resources):
                Precipes[item] = recipe
                to_visit.extend(ingredients_of(recipe))
        return Precipes, Erecipes
