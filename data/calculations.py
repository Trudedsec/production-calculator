import sys
import os
import traceback
from PyQt5.QtWidgets import QMessageBox
from root.resources.extractors import Extractors
from root.resources.beacons import Beacons
from root.data.upgrades import TechUpgrades
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))



class Calculator:
    def __init__(self, inputs, progress_callback=None, debug_mode=False):
        """
        Initialize with user inputs, progress callback, and optional debug mode.
        """
        self.inputs = inputs  # Store user inputs
        self.progress_callback = progress_callback  # For updating the progress bar
        self.debug_mode = debug_mode  # Enable/Disable debugging

    def start_calculation(self):
        """
        Start the calculation process, following the proper workflow.
        """
        try:
            # Collect user inputs and prepare to distribute data
            self.update_progress("Collecting inputs...")

            if self.debug_mode:
                print("Debug: Inputs collected successfully")
                # Early return for debugging
                return "Debug mode active - skipping calculations."

            # Step 1: Send data simultaneously to necessary modules
            self.update_progress("Distributing data to modules...")
            self.apply_upgrades()
            self.apply_beacons()
            self.extractors_data = self.get_extractor_data()

            # Ensure data collection order
            self.update_progress("Awaiting extractors data...")
            self.wait_for_extractors()

            # Producers step (Placeholder for future implementation)
            self.update_progress("Processing producers...")
            self.producers_data = self.calculate_producers()

            # Nodes step (Placeholder for future implementation)
            self.update_progress("Processing nodes...")
            self.nodes_data = self.calculate_nodes()

            # Aggregate all the data and perform final calculations
            final_result = self.aggregate_results()
            self.update_progress("Calculation complete.")
            return final_result

        except Exception as e:
            # Error handling: Debug mode will show traceback, otherwise display in the GUI
            if self.debug_mode:
                print(f"Debug Error: {traceback.format_exc()}")
                return "Error: Check logs for details."
            else:
                QMessageBox.critical(None, "Error", f"An unexpected error occurred: {str(e)}")
                return "Error: Something went wrong."

    def apply_upgrades(self):
        """Send inputs to `upgrades.py` for processing."""
        tech_upgrades = TechUpgrades()
        tech_upgrades.set_tech_levels_from_gui(self.inputs)

    def apply_beacons(self):
        """Send inputs to `beacons.py` for processing."""
        beacons = Beacons()
        # Explicitly pass the required parameters from `self.inputs`
        beacons.set_beacon_settings(
            beacon_tier=self.inputs.get('beacon_tier'),
            extractor_type=self.inputs.get('extractor_beacon_type'),
            producer_type=self.inputs.get('producer_beacon_type'),
            extractor_qty=self.inputs.get('extractor_beacon_quantity'),
            producer_qty=self.inputs.get('producer_beacon_quantity')
        )


    def get_extractor_data(self):
        """Request data from `extractors.py`."""
        extractors = Extractors(self.inputs['product'], self.inputs['target_amount'], self.inputs['min_yield'])
        return extractors.calculate_max_output()

    def wait_for_extractors(self):
        """Simulate waiting for extractors to complete processing."""
        # Dummy implementation; replace with actual async/sync checks
        self.update_progress("Extractors data received.")

    def calculate_producers(self):
        """Placeholder to handle producers (future development)."""
        return "Producers data placeholder"

    def calculate_nodes(self):
        """Placeholder to handle nodes (future development)."""
        return "Nodes data placeholder"

    def aggregate_results(self):
        """Combine all data and prepare final output."""
        # Simulate aggregation of data and return
        result = f"Final output: Extractors: {self.extractors_data}"
        return result

    def update_progress(self, status):
        """Update progress status through a callback or log."""
        if self.progress_callback:
            self.progress_callback(status)
        if self.debug_mode:
            print(f"Debug Progress: {status}")
