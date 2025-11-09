import yaml
import os


class Production_Chain:
    def __init__(self, yaml_path=None):
        # Default location if not specified
        if yaml_path is None:
            yaml_path = os.path.join(os.path.dirname(__file__), '..', 'Resources', 'Recipes.yaml')

        # Load YAML
        with open(yaml_path, 'r') as f:
            data = yaml.safe_load(f) or {}

        # --- Detect file type ---
        if 'complexities' in data:
            complexities = data['complexities']

            # Extract raw tier (COMPLEXITY_0)
            self.EXTRACTED_RESOURCES = list(complexities.get('COMPLEXITY_0', {}).keys())

            # Merge everything else into one chain
            merged = {}
            for comp_key, recipes in complexities.items():
                if comp_key != 'COMPLEXITY_0':
                    merged.update(recipes)
            self.production_chain = merged

        elif 'production_chain' in data:
            # Backward compatibility (flat file)
            self.production_chain = data['production_chain']
            self.EXTRACTED_RESOURCES = [
                name for name, details in self.production_chain.items()
                if list(details.keys()) == ['output']
            ]
        else:
            raise ValueError("YAML format not recognized (missing 'complexities' or 'production_chain').")

        # Complexity constants
        self.COMPLEXITY_UNKNOWN = "UNKNOWN"
        self.COMPLEXITY_0 = "COMPLEXITY_0"
        self.COMPLEXITY_1 = "COMPLEXITY_1"
        self.COMPLEXITY_2 = "COMPLEXITY_2"
        self.COMPLEXITY_3 = "COMPLEXITY_3"
        self.COMPLEXITY_4 = "COMPLEXITY_4"
        self.COMPLEXITY_5 = "COMPLEXITY_5"
        self.COMPLEXITY_6 = "COMPLEXITY_6"
        self.COMPLEXITY_7 = "COMPLEXITY_7"
        self.COMPLEXITY_8 = "COMPLEXITY_8"
        self.COMPLEXITY_9 = "COMPLEXITY_9"
        self.COMPLEXITY_SPECIAL = "COMPLEXITY_SPECIAL"

    # ------------------------------
    #   Recipe Classification
    # ------------------------------

    def categorize_recipe(self, recipe_name):
        """Determine complexity based on ingredient dependencies."""
        recipe = self.production_chain.get(recipe_name)
        if not recipe:
            return self.COMPLEXITY_UNKNOWN

        ingredients = [k for k in recipe if k != 'output']

        # COMPLEXITY_1: All ingredients are raw
        if all(i in self.EXTRACTED_RESOURCES for i in ingredients):
            return self.COMPLEXITY_1

        # COMPLEXITY_2: Mix of raw and processed
        if any(i in self.EXTRACTED_RESOURCES for i in ingredients):
            return self.COMPLEXITY_2

        # Recursive analysis of intermediate complexities
        intermediate_complexities = [self.categorize_recipe(i) for i in ingredients]
        complexity_hierarchy = [
            self.COMPLEXITY_1, self.COMPLEXITY_2, self.COMPLEXITY_3,
            self.COMPLEXITY_4, self.COMPLEXITY_5, self.COMPLEXITY_6
        ]

        for complexity in reversed(complexity_hierarchy):
            if any(c == complexity for c in intermediate_complexities):
                return complexity

        return self.COMPLEXITY_SPECIAL

    def get_recipe_complexity(self, recipe_name):
        return self.categorize_recipe(recipe_name)

    def get_recipe(self, recipe_name):
        return self.production_chain.get(recipe_name)

    def get_all_recipes_by_complexity(self, complexity_level):
        return {
            name: details
            for name, details in self.production_chain.items()
            if self.get_recipe_complexity(name) == complexity_level
        }

    # ------------------------------
    #   Recursive Recipe Mapping
    # ------------------------------

    def ProdRecipeList(self, product: str, Precipes=None):
        if Precipes is None:
            Precipes = {}
        recipe = self.get_recipe(product)
        if not recipe:
            return Precipes
        Precipes[product] = recipe
        for i in recipe:
            if i != 'output' and i not in self.EXTRACTED_RESOURCES:
                self.ProdRecipeList(i, Precipes)
        return Precipes

    def ExtRecipeList(self, product: str, Erecipes=None):
        if Erecipes is None:
            Erecipes = {}
        recipe = self.get_recipe(product)
        if not recipe:
            return Erecipes
        Erecipes[product] = recipe
        for i in recipe:
            if i != 'output' and i in self.EXTRACTED_RESOURCES:
                self.ExtRecipeList(i, Erecipes)
        return Erecipes

    def CombinedRecipeList(self, product: str, Precipes=None, Erecipes=None):
        if Precipes is None:
            Precipes = {}
        if Erecipes is None:
            Erecipes = {}
        recipe = self.get_recipe(product)
        if not recipe:
            return Precipes, Erecipes

        Precipes[product] = recipe
        if product in self.EXTRACTED_RESOURCES:
            Erecipes[product] = recipe

        for ingredient in recipe:
            if ingredient != 'output':
                if ingredient in self.EXTRACTED_RESOURCES:
                    self.ExtRecipeList(ingredient, Erecipes)
                else:
                    self.ProdRecipeList(ingredient, Precipes)
        return Precipes, Erecipes

        self.COMPLEXITY_UNKNOWN = "UNKNOWN"
        self.COMPLEXITY_0 = "COMPLEXITY_0"
        self.COMPLEXITY_1 = "COMPLEXITY_1"
        self.COMPLEXITY_2 = "COMPLEXITY_2"
        self.COMPLEXITY_3 = "COMPLEXITY_3"
        self.COMPLEXITY_4 = "COMPLEXITY_4"
        self.COMPLEXITY_5 = "COMPLEXITY_5"
        self.COMPLEXITY_6 = "COMPLEXITY_6"
        self.COMPLEXITY_7 = "COMPLEXITY_7"
        self.COMPLEXITY_8 = "COMPLEXITY_8"
        self.COMPLEXITY_9 = "COMPLEXITY_9"
        self.COMPLEXITY_SPECIAL = "COMPLEXITY_SPECIAL"
