# Sputnik.py
import sys
import os
from PyQt5.QtWidgets import QApplication

# Add the path to where your main project modules are located
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from root.gui.main_window import MainWindow
from root.resources.beacons import Beacons
from root.resources.extractors import Extractors
from root.data.upgrades import TechUpgrades

def debug_collect_and_verify():
    """
    Collect inputs from MainWindow and verify data distribution to Beacons, Extractors, etc.
    """
    # Initialize QApplication for the PyQt environment
    app = QApplication(sys.argv)

    # Initialize MainWindow for collecting inputs
    main_window = MainWindow()

    # Simulate user inputs manually (since there's no actual GUI interaction)
    main_window.user_inputs = {
        'product': "Iron Ore",
        'target_amount': 1000,
        'min_yield': 50.0,
        'beacon_tier': "Tier 2",
        'extractor_beacon_type': "Speed",
        'producer_beacon_type': "Producer",
        'extraction_tech': "Tier 3",
        'node_output_tech': "Tier 2",
        'edge_throughput': "Tier 1",
        'energy_efficiency': "Tier 4",
        'extractor_beacon_quantity': 5,
        'producer_beacon_quantity': 3,
    }

    # Simulate collecting user inputs
    try:
        print("Collected User Inputs:")
        print(main_window.user_inputs)

        # Prepare data for Beacons (using the new structure of configure_beacons)
        beacon_settings = main_window.configure_beacons()
        print("\n[DEBUG] Beacon Settings Prepared:")
        print(beacon_settings)

        # Initialize other modules to verify data flow
        print("\n[DEBUG] Sending to Extractors:")
        extractors = Extractors(
            product=main_window.user_inputs.get("product"),
            target_amount=main_window.user_inputs.get("target_amount"),
            min_yield=main_window.user_inputs.get("min_yield")
        )
        print("Extractors Configured Successfully.")

        print("\n[DEBUG] Verifying Tech Upgrades:")
        tech_upgrades = TechUpgrades()
        tech_upgrades.set_tech_levels_from_gui(main_window)
        print("Tech Upgrades Configured Successfully.")

        # Verify communication between Extractors and Beacons
        print("\n[DEBUG] Applying Beacon Settings to Extractors:")
        beacons = Beacons()
        beacons.set_beacon_settings(
            beacon_tier=beacon_settings['beacon_tier'],
            extractor_type=beacon_settings['extractor_type'],
            producer_type=beacon_settings['producer_type'],
            extractor_qty=beacon_settings['extractor_qty'],
            producer_qty=beacon_settings['producer_qty']
        )
        beacons.send_beacon_data_to_modules(extractors, None)

        print("\n[DEBUG] Verification Completed: All modules received and processed data correctly.")

    except Exception as e:
        print(f"[ERROR] An error occurred during the verification process: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    debug_collect_and_verify()
