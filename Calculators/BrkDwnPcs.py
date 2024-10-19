class Breakdown:
    def __init__(self, production_chain):
        self.production_chain = production_chain
        self.EXTRACTED_RESOURCES = Extractors.EXTRACTED_RESOURCES

    def breakdown_product(self, product, amount):
        try:
            recipe = self.production_chain.get_recipe(product)
        except KeyError as e:
            raise KeyError(f"Error in breakdown_product: Recipe for '{product}' not found. {str(e)}")

        raw_materials = {}
        data_tracker = {}

        for ingredient, quantity in recipe.items():
            if ingredient == 'output':
                continue

            total_quantity_needed = quantity * amount

            if ingredient in self.EXTRACTED_RESOURCES:
                # Update raw_materials dictionary
                if ingredient in raw_materials:
                    raw_materials[ingredient] += total_quantity_needed
                else:
                    raw_materials[ingredient] = total_quantity_needed

                # Update data_tracker dictionary
                if ingredient not in data_tracker:
                    data_tracker[ingredient] = []
                data_tracker[ingredient].append(f"Used in {product} for {total_quantity_needed}")

            else:
                # Recursively break down the sub-product
                sub_materials, sub_tracker = self.breakdown_product(ingredient, total_quantity_needed)

                # Update raw_materials with sub-materials
                for sub_material, sub_quantity in sub_materials.items():
                    if sub_material in raw_materials:
                        raw_materials[sub_material] += sub_quantity
                    else:
                        raw_materials[sub_material] = sub_quantity

                    # Update data_tracker with sub-material usage
                    if sub_material not in data_tracker:
                        data_tracker[sub_material] = []
                    data_tracker[sub_material].append(f"Used in {ingredient} for {sub_quantity} (as part of {product})")

                # Avoid double-counting by merging sub_tracker into data_tracker correctly
                for sub_material, tracker_info in sub_tracker.items():
                    if sub_material not in data_tracker:
                        data_tracker[sub_material] = tracker_info
                    else:
                        for info in tracker_info:
                            if info not in data_tracker[sub_material]:
                                data_tracker[sub_material].append(info)

        return raw_materials, data_tracker
