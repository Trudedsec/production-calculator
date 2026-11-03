import sys
import os
import logging
import math
from PyQt5.QtWidgets import QMessageBox
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from root.resources.extractors import Extractors
from root.data.recipes import Production_Chain
from root.data.beacons import Beacons
from root.data.upgrades import TechUpgrades
from root.Calculators.BrkDwnPcs import BreakdownManager

logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')

class Calculator:
    def __init__(self, inputs, progress_callback=None):
        self.inputs = inputs
        self.progress_callback = progress_callback
        self.results_log = {}

    def start_calculation(self):
        try:
            steps = [
                ("Sending data to modules...", 5, self.send_data_to_modules),
            ]

            for status, progress, action in steps:
                self.update_progress(status, progress)
                action()

            self.update_progress("Calculation complete.", 100)
            return self.results_log

        except Exception as e:
            logging.error(f"An unexpected error occurred: {str(e)}")
            QMessageBox.critical(None, "Error", f"An unexpected error occurred: {str(e)}")
            return {"error": f"An unexpected error occurred: {str(e)}"}

    def send_data_to_modules(self):
        self.apply_upgrades()
        self.apply_beacons()

    def apply_upgrades(self):
        tech_upgrades = TechUpgrades()
        tech_upgrades.set_tech_levels_from_gui(self.inputs)
        tech_settings = tech_upgrades.get_tech_data()
        self.results_log['tech_upgrades'] = tech_settings

    def apply_beacons(self):
        """Send inputs to `beacons.py` for processing."""
        beacons = Beacons()
        beacons.set_beacon_settings(
            beacon_tier=self.inputs.get('beacon_tier'),
            extractor_type=self.inputs.get('extractor_beacon_type'),
            producer_type=self.inputs.get('producer_beacon_type'),
            extractor_qty=self.inputs.get('extractor_beacon_quantity'),
            producer_qty=self.inputs.get('producer_beacon_quantity')
        )
        self.results_log['beacons'] = beacons


    def placeholder_action(self):
        pass

    def update_progress(self, status, progress_value):
        if self.progress_callback:
            self.progress_callback(status, progress_value)
        # Simulate fluctuating progress for flavor
        fluctuation = progress_value + math.floor(math.sin(progress_value) * 5)
        if fluctuation > 100:
            fluctuation = 100
        if self.progress_callback:
            self.progress_callback(status, fluctuation)

class ExtractorCalculator(Calculator):
    def __init__(self,inputs,progress_callback=None):
        super().__init__(inputs, progress_callback)
        self.inputs = inputs
        self.progress_callback = progress_callback

    def max_output(self):

        # Collect necessary data
        product = self.inputs['product']
        target_amount = self.inputs['target_amount']
        min_yield = self.inputs['min_yield']
        upgrades_instance = self.results_log.get('tech_upgrades')
        beacons = self.results_log.get('beacons')

        production_chain_instance = Production_Chain()
        # Create an Extractors instance and pass necessary data
        extractors = Extractors(product, target_amount, min_yield, production_chain_instance , beacons, upgrades_instance)
        max_output = extractors.results_log['max_output']

