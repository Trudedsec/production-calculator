from functools import lru_cache

# COMPLEXITY_0: Extracted Resources
EXTRACTED_RESOURCES = [
    'stone', 'coal', 'iron_ore', 'copper_ore', 'quartz', 'oil_barrel', 'oxygen',
    'bauxite_ore', 'graphite', 'titanium_ore', 'hafnium_ore', 'cobalt_ore',
]

class Production_Chain:
    def __init__(self):
        self.production_chain = {
            # COMPLEXITY_0: Level 0 Resources
            'iron_ore': {'output': 1},
            'copper_ore': {'output': 1},
            'coal': {'output': 1},
            'titanium_ore': {'output': 1},
            'cobalt_ore': {'output': 1},
            'stone': {'output': 1},
            'oil_barrel': {'output': 1},
            'quartz': {'output': 1},
            'bauxite_ore': {'output': 1},
            'hafnium_ore': {'output': 1},
            'oxygen': {'output': 1},
            'graphite': {'output': 1},

            # COMPLEXITY_1: Direct Processing
            'iron_plates': {'iron_ore': 2, 'coal': 0.2, 'output': 1},
            'copper_plates': {'copper_ore': 2, 'coal': 0.2, 'output': 1},
            'hg_copper_plates': {'copper_ore': 10, 'coal': 2, 'oxygen': 0.5, 'output': 1},
            'bricks': {'stone': 2, 'coal': 0.2, 'output': 1},
            'coal_ash': {'coal': 4, 'output': 0.5},
            'petroleum_barrel': {'oil_barrel': 10, 'output': 1},
            'silicon': {'quartz': 3, 'coal': 0.25, 'output': 1},
            'sulfur': {'petroleum_barrel': 1, 'output': 2},
            'aluminum': {'bauxite_ore': 2, 'coal': 1, 'oxygen': 0.5, 'output': 1},
            'hafnium_plate': {'hafnium_ore': 3, 'coal_ash': 0.6, 'oxygen': 0.2, 'output': 1},
            'graphene': {'graphite': 2, 'coal_ash': 0.2, 'output': 1},
            'titanium_plate': {'titanium_ore': 4, 'coal': 2, 'oxygen': 1, 'output': 1},
            'cobalt_plate': {'cobalt_ore': 3, 'coal': 2.5, 'oxygen': 1, 'output': 1},

            # COMPLEXITY_2: Intermediate Products
            'gears': {'iron_plates': 1, 'output': 2},
            'steel': {'iron_plates': 5, 'output': 1},
            'plastics': {'petroleum_barrel': 1, 'coal': 0.5, 'output': 3},
            'copper_cables': {'copper_plates': 1, 'output': 2},
            'hg_copper_cables': {'hg_copper_plates': 1, 'output': 2},
            'batteries': {'iron_plates': 1, 'copper_plates': 1, 'sulfur': 2, 'output': 1},
            'germanium': {'coal_ash': 0.2, 'output': 0.2},
            'silicon_dioxide': {'silicon': 1, 'oxygen': 2, 'output': 1},
            'low_k_dielectric': {'silicon_dioxide': 1, 'graphene': 2, 'output': 1},
            'phenolic_resin': {'petroleum_barrel': 1, 'coal': 4, 'coal_ash': 2, 'output': 1},
            'heat_sink': {'hg_copper_plates': 2, 'aluminum': 3, 'output': 4},
            'silicon_germanium': {'silicon': 1, 'germanium': 1, 'output': 2},
            'ap_material': {'hg_copper_plates': 1, 'phenolic_resin': 1, 'quartz': 1, 'output': 1},
            'germanium_sulfide': {'germanium': 2, 'sulfur': 2, 'output': 1},

            # COMPLEXITY_3: Advanced Intermediate Products
            'nanowires': {'hafnium_plate': 1, 'silicon_germanium': 1, 'oxygen': 1, 'graphene': 1.5, 'output': 1},
            'high_k_dielectric': {'hafnium_plate': 1, 'low_k_dielectric': 1, 'sulfur': 2, 'output': 1},
            'metal_gate': {'high_k_dielectric': 1, 'titanium_plate': 16, 'cobalt_plate': 16, 'output': 1},

            # COMPLEXITY_4: Chips and Specialized Components
            'gen1_chip': {'silicon': 2, 'copper_cables': 3, 'output': 1},
            'gen2_chip': {'silicon_dioxide': 1, 'copper_cables': 5, 'aluminum': 1, 'output': 1},
            'gen3_chip': {'low_k_dielectric': 1, 'copper_cables': 7, 'aluminum': 3, 'phenolic_resin': 1, 'output': 1},
            'gen4_chip': {'high_k_dielectric': 1, 'hg_copper_cables': 3, 'heat_sink': 1, 'phenolic_resin': 1, 'silicon_germanium': 1, 'output': 1},
            'gen5_chip': {'metal_gate': 1, 'hg_copper_cables': 5, 'heat_sink': 3, 'ap_material': 2, 'nanowires': 2, 'germanium_sulfide': 3, 'output': 1},
            'fuel_cell': {'coal': 10, 'petroleum_barrel': 10, 'output': 1},

            # COMPLEXITY_5: High-Level Assemblies and Final Products
            'light_density_structures': {'copper_plates': 20, 'plastics': 5, 'steel': 2, 'output': 1},
            'rocket_control_units': {'gen5_chip': 1, 'gen4_chip': 5, 'gen3_chip': 10, 'gen2_chip': 25, 'gen1_chip': 50, 'output': 1},
            'rocket_parts': {'fuel_cell': 4, 'light_density_structures': 4, 'rocket_control_units': 4, 'output': 1},
            'satellite': {'copper_plates': 300, 'iron_plates': 180, 'plastics': 300, 'gen5_chip': 100, 'fuel_cell': 50, 'steel': 300, 'output': 1},

            # COMPLEXITY_6: Science Packs
            'red_science': {'gears': 0.5, 'output': 1},
            'green_science': {'copper_cables': 12, 'bricks': 4, 'output': 1},
            'blue_science': {'silicon': 8, 'gen1_chip': 4, 'output': 1},
            'purple_science': {'sulfur': 20, 'gen4_chip': 4, 'output': 1},
            'yellow_science': {'gen3_chip': 2, 'gen2_chip': 4, 'sulfur': 8, 'output': 1},
            'white_science': {'satellite': 1, 'rocket_parts': 100, 'output': 400},

            # COMPLEXITY_SPECIAL: Additive's
            'drone': {'gen1_chip': 1, 'gen2_chip': 1, 'copper_cables': 8, 'gears': 2, 'output': 1},
        }

    # Define constants for complexity levels
    COMPLEXITY_UNKNOWN = "UNKNOWN"
    COMPLEXITY_1 = "COMPLEXITY_1"
    COMPLEXITY_2 = "COMPLEXITY_2"
    COMPLEXITY_3 = "COMPLEXITY_3"
    COMPLEXITY_4 = "COMPLEXITY_4"
    COMPLEXITY_5 = "COMPLEXITY_5"
    COMPLEXITY_6 = "COMPLEXITY_6"
    COMPLEXITY_SPECIAL = "COMPLEXITY_SPECIAL"

    def categorize_recipe(self, recipe_name):
        """Dynamically determine the complexity level of the recipe based on its ingredients."""
        recipe = self.production_chain.get(recipe_name)
        if not recipe:
            return self.COMPLEXITY_UNKNOWN


        ingredients = [ingredient for ingredient in recipe if ingredient != 'output']

        # COMPLEXITY_1: If all ingredients are raw materials
        if all(ingredient in EXTRACTED_RESOURCES for ingredient in ingredients):
            return self.COMPLEXITY_1

        # COMPLEXITY_2: If there is a mixture of extracted resources and produced intermediates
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


        for complexity in reversed(complexity_hierarchy):  # Iterate from highest to lowest complexity
            if any(comp == complexity for comp in intermediate_complexities):
                return complexity

        return self.COMPLEXITY_SPECIAL


#INFO: FINDS RECIPE BY COMPLEXITY LEVEL
    def get_recipe_complexity(self, recipe_name):
        """Get the complexity level for a given recipe."""
        return self.categorize_recipe(recipe_name)


#INFO: RETURNS 1 RECIPE CALL
    def get_recipe(self, recipe_name):
        """Get the recipe details for a given product."""
        return self.production_chain.get(recipe_name, None)


#INFO: GETS ALL RECIPES BY COMPLEXITY LEVEL
    def get_all_recipes_by_complexity(self, complexity_level):
        """Get all recipes for a given complexity level."""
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
        if not recipe:
            return Precipes

        Precipes[product] = recipe

        for ingredient in recipe:
            if ingredient != 'output' and ingredient not in EXTRACTED_RESOURCES:
                self.ProdRecipeList(ingredient, Precipes)

        return Precipes


#INFO: GETS EXTRACTED
    def ExtRecipeList(self, product:str, Erecipes=None):
        if Erecipes is None:
            Erecipes = {}

        recipe = self.get_recipe(product)
        if not recipe:
            return Erecipes

        Erecipes[product] = recipe

        for ingredient in recipe:
            if ingredient != 'output' and ingredient in EXTRACTED_RESOURCES:
                self.ExtRecipeList(ingredient, Erecipes)

        return Erecipes


#INFO: GETS BOTH RECIPE LISTS AS ONE
    def CombinedRecipeList(self, product: str, Precipes=None, Erecipes=None):
        if Precipes is None:
            Precipes = {}
        if Erecipes is None:
            Erecipes = {}

        recipe = self.get_recipe(product)
        if not recipe:
            return Precipes, Erecipes

        # Add the product to the appropriate list
        Precipes[product] = recipe
        if product in EXTRACTED_RESOURCES:
            Erecipes[product] = recipe

        # Process ingredients
        for ingredient in recipe:
            if ingredient != 'output':
                # Add to extracted resources if it is one
                if ingredient in EXTRACTED_RESOURCES:
                    self.ExtRecipeList(ingredient, Erecipes)
                # Add to intermediate/final products otherwise
                else:
                    self.ProdRecipeList(ingredient, Precipes)

        return Precipes, Erecipes