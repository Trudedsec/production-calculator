from Core.Data.modes import EMPIRE, INFINITE, find_mode
from Core.errors import RecipeNotFound, lookup

# COMPLEXITY_0: Extracted Resources
EXTRACTED_RESOURCES = [
    'stone', 'coal', 'iron_ore', 'copper_ore', 'quartz', 'oil_barrel', 'oxygen',
    'bauxite_ore', 'graphite', 'titanium_ore', 'hafnium_ore', 'cobalt_ore',
]

# Recipe keys that describe the recipe instead of naming an ingredient.
# 'Yield':the output ignores the resource's yield.
# 'Energy': power one building uses per tick, before beacons and the efficiency upgrade.
# 'Byproduct':what one building makes, on top of 'output'.
RECIPE_TAGS = {'output', 'Yield', 'Energy', 'Byproduct'}


def ingredients_of(recipe):
    return {name: qty for name, qty in recipe.items() if name not in RECIPE_TAGS}



# What Infinite makes differently from Factory Empire, and what only Infinite has.
# Anything not listed here is the same in both modes.
INFINITE_RECIPES = {
    # COMPLEXITY_1: Direct Processing
    'petroleum_barrel': {'oil_barrel': 10, 'output': 1, 'Byproduct': {'sulfur': 1}, 'Energy': 3},

    # COMPLEXITY_2: Intermediate Products
    'insulated_wire': {'copper_cables': 2, 'plastics': 1, 'output': 4, 'Energy': 2},
    'electrolyte': {'sulfur': 6, 'plastics': 2, 'output': 6, 'Energy': 2},
    'batteries': {'copper_plates': 1, 'iron_plates': 1, 'electrolyte': 6, 'output': 2, 'Energy': 6},
    'hg_copper_ore': {'copper_ore': 1, 'sulfur': 1, 'output': 1, 'Energy': 8},
    'hg_copper_plates': {'hg_copper_ore': 1, 'output': 1, 'Energy': 8},
    'heat_sink': {'aluminum': 4, 'output': 8, 'Energy': 8},

    # COMPLEXITY_3: Advanced Intermediate Products
    'gate_array': {'metal_gate': 1, 'nanowires': 2, 'germanium_sulfide': 3, 'output': 2, 'Energy': 8},
    'circuit_board': {'insulated_wire': 2, 'plastics': 2, 'output': 12, 'Energy': 6},
    'relay': {'circuit_board': 12, 'copper_cables': 2, 'output': 12, 'Energy': 6},
    'servo': {'relay': 6, 'output': 2, 'Energy': 6},

    # COMPLEXITY_4: Chips and Specialized Components
    'gen1_chip': {'silicon': 2, 'copper_cables': 3, 'output': 6, 'Energy': 8},
    'gen2_chip': {'silicon_dioxide': 1, 'insulated_wire': 5, 'aluminum': 1, 'output': 1, 'Energy': 8},
    'gen3_chip': {'low_k_dielectric': 1, 'insulated_wire': 7, 'aluminum': 3, 'phenolic_resin': 1, 'output': 2, 'Energy': 8},
    'gen4_chip': {'high_k_dielectric': 1, 'hg_copper_cables': 3, 'heat_sink': 1, 'phenolic_resin': 1, 'silicon_germanium': 1, 'output': 2, 'Energy': 8},
    'gen5_chip': {'gate_array': 2, 'hg_copper_cables': 5, 'heat_sink': 3, 'ap_material': 2, 'output': 2, 'Energy': 32},

    # COMPLEXITY_5: High-Level Assemblies and Final Products
    'rocket_control_units': {'gen5_chip': 1, 'gen4_chip': 4, 'gen3_chip': 12, 'gen2_chip': 30, 'gen1_chip': 60, 'output': 1, 'Energy': 6},
    'satellite': {'copper_plates': 300, 'plastics': 300, 'gen5_chip': 100, 'fuel_cell': 50, 'steel': 360, 'output': 1, 'Energy': 20},

    # COMPLEXITY_6: Science Packs
    'red_science': {'gears': 0.5, 'output': 1.6, 'Energy': 3},
    'green_science': {'copper_cables': 14, 'bricks': 4, 'output': 16, 'Energy': 3},
    'blue_science': {'silicon': 8, 'gen1_chip': 12, 'output': 16, 'Energy': 3},
    'purple_science': {'sulfur': 20, 'gen2_chip': 4, 'output': 16, 'Energy': 3},
    'yellow_science': {'gen3_chip': 2, 'gen2_chip': 4, 'sulfur': 8, 'output': 16, 'Energy': 3},
    'white_science': {'satellite': 1, 'rocket_parts': 100, 'output': 6400, 'Energy': 16},
    'dark_science': {'red_science': 16, 'green_science': 16, 'blue_science': 16, 'purple_science': 16, 'yellow_science': 16, 'white_science': 16, 'output': 16, 'Energy': 6},

    # COMPLEXITY_SPECIAL: Additive's
    'drone': {'gen2_chip': 1, 'servo': 1, 'gears': 4, 'output': 1, 'Energy': 16},
}


class Production_Chain:
    def __init__(self, mode=EMPIRE):
        self.mode = find_mode(mode).name
        self.production_chain = {
            # COMPLEXITY_0: Level 0 Resources
            'iron_ore': {'output': 1, 'Energy': 1},
            'copper_ore': {'output': 1, 'Energy': 1},
            'coal': {'output': 1, 'Energy': 1},
            'titanium_ore': {'output': 1, 'Energy': 8},
            'cobalt_ore': {'output': 1, 'Energy': 8},
            'stone': {'output': 1, 'Energy': 1},
            'oil_barrel': {'output': 1, 'Energy': 2},
            'quartz': {'output': 1, 'Energy': 8},
            'bauxite_ore': {'output': 1, 'Energy': 8},
            'hafnium_ore': {'output': 1, 'Energy': 8},
            'oxygen': {'output': .5, 'Yield': False, 'Energy': 8},
            'graphite': {'output': 1, 'Energy': 8},

            # COMPLEXITY_1: Direct Processing
            'iron_plates': {'iron_ore': 2, 'coal': 0.2, 'output': 1, 'Energy': 0},
            'copper_plates': {'copper_ore': 2, 'coal': 0.2, 'output': 1, 'Energy': 0},
            'hg_copper_plates': {'copper_ore': 10, 'coal': 2, 'oxygen': 0.5, 'output': 1, 'Energy': 8},
            'bricks': {'stone': 2, 'coal': 0.1, 'output': 1, 'Energy': 0},
            'coal_ash': {'coal': 4, 'output': 0.5, 'Energy': 4},
            'petroleum_barrel': {'oil_barrel': 10, 'output': 1, 'Energy': 3},
            'silicon': {'quartz': 3, 'coal': 0.25, 'output': 1, 'Energy': 8},
            'sulfur': {'petroleum_barrel': 1, 'output': 2, 'Energy': 2},
            'aluminum': {'bauxite_ore': 2, 'coal': 1, 'oxygen': 0.5, 'output': 1, 'Energy': 8},
            'hafnium_plate': {'hafnium_ore': 3, 'coal': 0.6, 'oxygen': 0.2, 'output': 1, 'Energy': 8},
            'graphene': {'graphite': 2, 'coal_ash': 0.2, 'output': 1, 'Energy': 8},
            'titanium_plate': {'titanium_ore': 4, 'coal': 2, 'oxygen': 1, 'output': 1, 'Energy': 32},
            'cobalt_plate': {'cobalt_ore': 3, 'coal': 2.5, 'oxygen': 1, 'output': 1, 'Energy': 32},

            # COMPLEXITY_2: Intermediate Products
            'gears': {'iron_plates': 1, 'output': 2, 'Energy': 2},
            'steel': {'iron_plates': 5, 'output': 1, 'Energy': 3},
            'plastics': {'petroleum_barrel': 1, 'coal': 0.5, 'output': 3, 'Energy': 2},
            'copper_cables': {'copper_plates': 1, 'output': 2, 'Energy': 2},
            'hg_copper_cables': {'hg_copper_plates': 1, 'output': 2, 'Energy': 8},
            'batteries': {'iron_plates': 1, 'copper_plates': 1, 'sulfur': 2, 'output': 1, 'Energy': 6},
            'germanium': {'coal_ash': 0.2, 'output': 0.2, 'Energy': 8},
            'silicon_dioxide': {'silicon': 1, 'oxygen': 2, 'output': 1, 'Energy': 8},
            'low_k_dielectric': {'silicon_dioxide': 1, 'graphene': 2, 'output': 1, 'Energy': 8},
            'phenolic_resin': {'petroleum_barrel': 1, 'coal': 4, 'coal_ash': 2, 'output': 1, 'Energy': 8},
            'heat_sink': {'hg_copper_plates': 2, 'aluminum': 3, 'output': 4, 'Energy': 8},
            'silicon_germanium': {'silicon': 1, 'germanium': 1, 'output': 2, 'Energy': 8},
            'ap_material': {'hg_copper_plates': 1, 'phenolic_resin': 1, 'quartz': 1, 'output': 1, 'Energy': 16},
            'germanium_sulfide': {'germanium': 2, 'sulfur': 2, 'output': 1, 'Energy': 32},

            # COMPLEXITY_3: Advanced Intermediate Products
            'nanowires': {'hafnium_plate': 1, 'silicon_germanium': 1, 'oxygen': 1, 'graphene': 1.5, 'output': 1, 'Energy': 8},
            'high_k_dielectric': {'hafnium_plate': 1, 'low_k_dielectric': 1, 'sulfur': 2, 'output': 1, 'Energy': 8},
            'metal_gate': {'high_k_dielectric': 1, 'titanium_plate': 16, 'cobalt_plate': 16, 'output': 1, 'Energy': 8},

            # COMPLEXITY_4: Chips and Specialized Components
            'gen1_chip': {'silicon': 2, 'copper_cables': 3, 'output': 1, 'Energy': 8},
            'gen2_chip': {'silicon_dioxide': 1, 'copper_cables': 5, 'aluminum': 1, 'output': 1, 'Energy': 8},
            'gen3_chip': {'low_k_dielectric': 1, 'copper_cables': 7, 'aluminum': 3, 'phenolic_resin': 1, 'output': 2, 'Energy': 8},
            'gen4_chip': {'high_k_dielectric': 1, 'hg_copper_cables': 3, 'heat_sink': 1, 'phenolic_resin': 1, 'silicon_germanium': 1, 'output': 1, 'Energy': 8},
            'gen5_chip': {'metal_gate': 1, 'hg_copper_cables': 5, 'heat_sink': 3, 'ap_material': 2, 'nanowires': 2, 'germanium_sulfide': 3, 'output': 1, 'Energy': 32},
            'fuel_cell': {'coal': 10, 'petroleum_barrel': 10, 'output': 1, 'Energy': 6},

            # COMPLEXITY_5: High-Level Assemblies and Final Products
            'light_density_structures': {'copper_plates': 20, 'plastics': 5, 'steel': 2, 'output': 1, 'Energy': 6},
            'rocket_control_units': {'gen5_chip': 1, 'gen4_chip': 5, 'gen3_chip': 10, 'gen2_chip': 25, 'gen1_chip': 50, 'output': 1, 'Energy': 6},
            'rocket_parts': {'fuel_cell': 4, 'light_density_structures': 4, 'rocket_control_units': 4, 'output': 1, 'Energy': 20},
            'satellite': {'copper_plates': 300, 'iron_plates': 180, 'plastics': 300, 'gen5_chip': 100, 'fuel_cell': 50, 'steel': 300, 'output': 1, 'Energy': 20},

            # COMPLEXITY_6: Science Packs
            'red_science': {'gears': 0.5, 'output': 0.1, 'Energy': 3},
            'green_science': {'copper_cables': 14, 'bricks': 4, 'output': 1, 'Energy': 3},
            'blue_science': {'silicon': 8, 'gen1_chip': 4, 'output': 1, 'Energy': 3},
            'purple_science': {'sulfur': 20, 'gen2_chip': 4, 'output': 1, 'Energy': 3},
            'yellow_science': {'gen3_chip': 2, 'gen2_chip': 4, 'sulfur': 8, 'output': 1, 'Energy': 3},
            'white_science': {'satellite': 1, 'rocket_parts': 100, 'output': 400, 'Energy': 16},

            # COMPLEXITY_SPECIAL: Additive's
            'drone': {'gen1_chip': 1, 'gen2_chip': 1, 'copper_cables': 8, 'gears': 2, 'output': 1, 'Energy': 16},
        }
        if self.mode == INFINITE:
            self.production_chain.update(INFINITE_RECIPES)

    COMPLEXITY_UNKNOWN = "UNKNOWN"
    COMPLEXITY_1 = "COMPLEXITY_1"
    COMPLEXITY_2 = "COMPLEXITY_2"
    COMPLEXITY_3 = "COMPLEXITY_3"
    COMPLEXITY_4 = "COMPLEXITY_4"
    COMPLEXITY_5 = "COMPLEXITY_5"
    COMPLEXITY_6 = "COMPLEXITY_6"
    COMPLEXITY_SPECIAL = "COMPLEXITY_SPECIAL"

    def categorize_recipe(self, recipe_name):
        recipe = self.production_chain.get(recipe_name)
        if not recipe:
            return self.COMPLEXITY_UNKNOWN

        ingredients = list(ingredients_of(recipe))

        if all(ingredient in EXTRACTED_RESOURCES for ingredient in ingredients):
            return self.COMPLEXITY_1

        if any(ingredient in EXTRACTED_RESOURCES for ingredient in ingredients):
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


#INFO: FINDS RECIPE BY COMPLEXITY LEVEL
    def get_recipe_complexity(self, recipe_name):
        return self.categorize_recipe(recipe_name)


#INFO: RETURNS 1 RECIPE CALL
    def get_recipe(self, recipe_name):
        return lookup(self.production_chain, recipe_name, "recipe", RecipeNotFound)


#INFO: GETS ALL RECIPES BY COMPLEXITY LEVEL
    def get_all_recipes_by_complexity(self, complexity_level):
        return {
            name: details
            for name, details in self.production_chain.items()
            if self.get_recipe_complexity(name) == complexity_level
        }


#INFO: GETS PRODUCED RECIPE LIST
    def ProdRecipeList(self, product: str, Precipes=None):
        if Precipes is None:
            Precipes = {}

        recipe = self.get_recipe(product)
        Precipes[product] = recipe

        for ingredient in ingredients_of(recipe):
            if ingredient not in EXTRACTED_RESOURCES:
                self.ProdRecipeList(ingredient, Precipes)

        return Precipes


#INFO: GETS EXTRACTED
    def ExtRecipeList(self, product:str, Erecipes=None):
        if Erecipes is None:
            Erecipes = {}

        recipe = self.get_recipe(product)
        Erecipes[product] = recipe

        for ingredient in ingredients_of(recipe):
            if ingredient in EXTRACTED_RESOURCES:
                self.ExtRecipeList(ingredient, Erecipes)

        return Erecipes


#INFO: GETS BOTH RECIPE LISTS AS ONE
    def CombinedRecipeList(self, product: str, Precipes=None, Erecipes=None):
        if Precipes is None:
            Precipes = {}
        if Erecipes is None:
            Erecipes = {}

        recipe = self.get_recipe(product)
        Precipes[product] = recipe
        if product in EXTRACTED_RESOURCES:
            Erecipes[product] = recipe

        for ingredient in ingredients_of(recipe):
            if ingredient in EXTRACTED_RESOURCES:
                self.ExtRecipeList(ingredient, Erecipes)
            else:
                self.ProdRecipeList(ingredient, Precipes)

        return Precipes, Erecipes