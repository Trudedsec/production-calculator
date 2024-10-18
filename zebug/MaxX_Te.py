import sys
import os

# Adjust sys.path to include the base directory containing 'root'
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from root.resources.extractors import Extractors
from root.resources.beacons import Beacons
from root.data.upgrades import TechUpgrades

class BeaconMaxX:
    TOTAL_SLOTS = 16  # Fixed total slots for extractors and beacons

    def __init__(self, product, target_amount, min_yield, num_beacons, efficiency_bonus, extraction_bonus):
        """
        Initializes the BeaconMaxX class with the product, target amount, yield, number of beacons, 
        beacon efficiency bonus, and extraction tech bonus.
        """
        self.product = product
        self.target_amount = target_amount
        self.min_yield = min_yield
        self.num_beacons = num_beacons
        self.efficiency_bonus = efficiency_bonus
        self.extraction_bonus = extraction_bonus

    def run_debug(self):
        """
        Run the debug to interact with Extractors and verify values.
        """
        # Create an instance of Beacons with the necessary settings
        beacons_instance = Beacons()
        beacons_instance.set_beacon_settings(
            beacon_tier="Tier 2",  # Example value
            extractor_type="Speed",  # Example value
            producer_type=None,  # No producer used here
            extractor_qty=self.num_beacons,
            producer_qty=0
        )

        # Create an instance of Extractors with the input parameters and pass the Beacons instance
        extractor_instance = Extractors(
            product=self.product,
            target_amount=self.target_amount,
            min_yield=self.min_yield,
            beacons_instance=beacons_instance
        )

        # Set beacon settings in Extractors using the instance from Beacons
        extractor_instance.set_beacon_settings_from_data({
            'efficiency_bonus': beacons_instance.efficiency_bonus(),
            'extractor_beacon_quantity': beacons_instance.extractor_beacon_quantity(),
            'energy_cost': beacons_instance.energy_cost()
        })

        # Set tech settings in Extractors
        extractor_instance.set_tech_settings_from_data({
            'extraction_bonus': self.extraction_bonus
        })

        # **Calculate Max Output**
        max_output = extractor_instance.calculate_max_output()
        print(f"[DEBUG] Max Output for {self.product}: {max_output}")

        # **Find Extracted Resources**
        extracted_resources = extractor_instance.find_extracted_resources()
        print(f"[DEBUG] Extracted Resources: {extracted_resources}")

        # **Calculate Total Extractors Needed**
        extractors_needed = extractor_instance.calculate_total_extractors_needed()
        print(f"[DEBUG] Extractors Needed: {extractors_needed}")

if __name__ == "__main__":
    # Parameters provided by the user
    product = "Batteries"
    target_amount = 200
    min_yield = 0.5  # 50% yield
    num_beacons = 2  # 2 beacons
    efficiency_bonus = 16  # Total efficiency bonus of 16% from 2 Tier 2 speed beacons
    extraction_bonus = 3.0  # 300% extraction tech bonus from Tier 5

    # Create BeaconMaxX instance and run debug to interact with Extractors
    extractor_debug = BeaconMaxX(product, target_amount, min_yield, num_beacons, efficiency_bonus, extraction_bonus)
    extractor_debug.run_debug()
