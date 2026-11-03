import sys
import os
import pandas as pd
import logging
from PyQt5.QtWidgets import QApplication

# Adjust the path for imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from root.resources.Producers import Producer
from root.data.recipes import Production_Chain, EXTRACTED_RESOURCES
from root.gui.table_view import ProductionTree  # CODE_INTERACT: Import ProductionTree for visual representation

# Set up logging for debugging purposes
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')

class ProductionData:
    def __init__(self):
        # Initialize DataFrame to store production data
        self.data = pd.DataFrame(columns=['Product', 'Produced Amount', 'Category', 'Production Slots', 'Connections', 'Beacon Efficiency', 'Throughput'])

    # Only collect distinct items, categorized properly
    def collect_production_data(self, producer: Producer):
        produced_amount = producer.calculate_base_throughput()
        slots = max(0, producer.current_slots - (producer.beacons.producer_beacon_quantity or 0))
        connections = producer.current_connections
        beacon_efficiency = producer.efficiency_bonus or 0.0
        throughput = produced_amount * (1 + beacon_efficiency)

        # Determine if resource is extracted or produced
        category = "Extracted" if producer.recipe_name in EXTRACTED_RESOURCES else "Produced"

        # Create a DataFrame for this data
        new_data = pd.DataFrame([{
            'Product': producer.recipe_name,
            'Produced Amount': produced_amount,
            'Category': category,
            'Production Slots': slots,
            'Connections': connections,
            'Beacon Efficiency': beacon_efficiency,
            'Throughput': throughput
        }])

        new_data = new_data.dropna(how='all')  # Remove all-NA rows
        self.data = pd.concat([self.data, new_data], ignore_index=True)

        # Collect intermediate data based on recipe
        self.collect_intermediate_resources(producer, produced_amount)

    def collect_intermediate_resources(self, producer: Producer, produced_amount: float):
        production_chain = Production_Chain()
        recipe = production_chain.get_recipe(producer.recipe_name)

        for ingredient, amount in recipe.items():
            if ingredient != 'output':
                intermediate_produced_amount = amount * produced_amount
                category = "Extracted" if ingredient in EXTRACTED_RESOURCES else "Produced"

                new_data = pd.DataFrame([{
                    'Product': ingredient,
                    'Produced Amount': intermediate_produced_amount,
                    'Category': category,
                    'Production Slots': pd.NA,
                    'Connections': pd.NA,
                    'Beacon Efficiency': pd.NA,
                    'Throughput': pd.NA
                }])

                new_data = new_data.dropna(how='all')
                self.data = pd.concat([self.data, new_data], ignore_index=True)


    def display_data(self):
        app = QApplication(sys.argv)

        # Separate produced and extracted categories
        extracted_data = self.data[self.data['Category'] == "Extracted"]
        produced_data = self.data[self.data['Category'] == "Produced"]

        # Create a single production tree with both categories properly divided
        production_tree_widget = ProductionTree(
            product=self.data['Product'].iloc[0],
            target_amount=self.data['Produced Amount'].iloc[0],
            extracted_data=extracted_data,
            produced_data=produced_data,
            min_yield=1.0,
            beacons_instance=None
        )

        production_tree_widget.setWindowTitle("Production Data Table")
        production_tree_widget.resize(800, 600)
        production_tree_widget.show()

        sys.exit(app.exec_())


    def get_data(self):
        """Returns the production data as a DataFrame for further processing."""  
        return self.data
