# bacon.py
import sys
import os

# Step 1: Adjust sys.path to include the base directory containing 'root'
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Step 2: Import from root.resources modules
from root.resources.beacons import Beacons
from root.resources.extractors import Extractors

def validate_user_inputs(user_inputs):
    """
    Validate if all necessary inputs are present and correctly set in user_inputs.
    """
    required_keys = [
        'product', 'target_amount', 'min_yield',
        'beacon_tier', 'extractor_beacon_type', 'producer_beacon_type',
        'extraction_tech', 'node_output_tech', 'edge_throughput',
        'energy_efficiency', 'extractor_beacon_quantity', 'producer_beacon_quantity'
    ]

    missing_keys = [key for key in required_keys if key not in user_inputs or user_inputs[key] is None]

    if missing_keys:
        print(f"Validation Failed: Missing keys - {', '.join(missing_keys)}")
        return False
    else:
        print("Validation Success: All required keys are present.")
        return True

def debug_beacon_extractor_interaction():
    # Initialize Beacon and Extractor objects
    beacons = Beacons()
    extractor = Extractors("iron_ore", 1000, 10)

    # Step 1: Set test beacon settings
    beacons.set_beacon_settings("Tier 2", "Speed", "Producer", 5, 3)

    # Example of user inputs to validate
    user_inputs = {
        'product': "Iron Ore",
        'target_amount': 1000,
        'min_yield': 50,
        'beacon_tier': "Tier 2",
        'extractor_beacon_type': "Speed",
        'producer_beacon_type': "Producer",
        'extraction_tech': "Tier 3",
        'node_output_tech': "Tier 2",
        'edge_throughput': "Tier 1",
        'energy_efficiency': "Tier 4",
        'extractor_beacon_quantity': 7,
        'producer_beacon_quantity': 2,
    }

    # Run the validation check
    is_valid = validate_user_inputs(user_inputs)
    if not is_valid:
        print("Please check and update the user inputs.")
        return

    # If inputs are valid, continue with the rest of your debugging logic
    beacons.send_beacon_data_to_modules(extractor, None)
    print("Beacon and extractor settings successfully applied.")

# Run the debug function
if __name__ == "__main__":
    debug_beacon_extractor_interaction()

def debug_beacon_extractor_interaction():
    # Initialize Beacon and Extractor objects
    beacons = Beacons()
    extractor = Extractors("iron_ore", 1000, 10)

    # Step 1: Set test beacon settings
    beacons.set_beacon_settings("Tier 2", "Speed", "Producer", 5, 3)

    # Step 2: Send beacon data to extractor
    beacons.send_beacon_data_to_modules(extractor, None)

    # Step 3: Print extractor state to confirm correct settings were received
    print("---- Extractor Settings After Receiving Data ----")
    print(f"Beacon Type: {extractor.beacon_type}")
    print(f"Beacon Tier: {extractor.beacon_tier}")
    print(f"Efficiency Bonus: {extractor.efficiency_bonus}")
    print(f"Consumption Penalty: {extractor.consumption_penalty}")
    print(f"Energy Cost: {extractor.energy_cost}")
    print(f"Number of Beacons: {extractor.num_beacons}")

# Run the debug function
if __name__ == "__main__":
    debug_beacon_extractor_interaction()
