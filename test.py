# test.py

# Individual Imports
from root.resources.extractors import Extractors
from .beacons import Beacons
from root.data.recipes import Production_Chain
from root.data.upgrades import TechUpgrades
from root.gui.gui_main_window import MainWindow

def test_individual_modules():
    print("\n==== Individual Module Tests ====")
    
    # 1. Test Production_Chain from recipes.py
    try:
        production_chain = Production_Chain()
        print("Production_Chain loaded successfully.")
        # Test a recipe
        sample_recipe = production_chain.get_recipe('iron_plates')
        print(f"Recipe for 'iron_plates': {sample_recipe}")
    except Exception as e:
        print(f"Error testing Production_Chain: {e}")
    
    # 2. Test Beacons from beacons.py
    try:
        beacons = Beacons()
        print("Beacons class initialized successfully.")
        # Set and print beacon settings
        beacons.update_efficiency_bonus("Tier 1")
        print(f"Efficiency Bonus for Tier 1: {beacons.efficiency_bonus}")
    except Exception as e:
        print(f"Error testing Beacons: {e}")

    # 3. Test TechUpgrades from upgrades.py
    try:
        tech_upgrades = TechUpgrades()
        print("TechUpgrades initialized successfully.")
        # Example of setting tech levels
        tech_upgrades.extraction_tech_level = 3
        bonus = tech_upgrades.get_extraction_bonus()
        print(f"Extraction bonus for level 3: {bonus}")
    except Exception as e:
        print(f"Error testing TechUpgrades: {e}")

def test_integration():
    print("\n==== Integration Tests ====")

    # 1. Instantiate MainWindow from gui_main_window.py (simulated instance)
    try:
        gui = MainWindow()
        print("MainWindow instance created for integration testing.")
    except Exception as e:
        print(f"Error creating MainWindow: {e}")

    # 2. Test interaction between Extractors and Beacons
    try:
        # Instantiate Extractors
        extractors = Extractors(product="iron_ore", target_amount=1000, min_yield=20)
        print("Extractors initialized.")

        # Instantiate Beacons
        beacons = Beacons()
        beacons.set_beacon_settings_from_gui(gui)  # Simulate getting settings from GUI
        
        # Apply beacon settings to Extractors
        beacons.send_beacon_data_to_modules(extractors, None)  # Assuming no Producers for this test
        print("Beacon settings applied to Extractors.")
        
        # Verify output
        extractors_max_output = extractors.calculate_max_output(num_extractors=5)
        print(f"Calculated max output for extractors: {extractors_max_output}")
    except Exception as e:
        print(f"Error during Extractors & Beacons integration: {e}")

    # 3. Test Extractors & TechUpgrades
    try:
        tech_upgrades = TechUpgrades()
        tech_upgrades.set_tech_levels_from_gui(gui)  # Simulate settings from GUI
        
        # Apply tech settings to Extractors
        extractors.set_tech_settings(
            tech_upgrades.get_extraction_bonus(),
            tech_upgrades.get_extraction_bonus(),
            tech_upgrades.get_node_output_multiplier(),
            tech_upgrades.get_edge_throughput_limit()
        )
        
        print("Tech settings applied to Extractors.")
        total_extractors_needed, tracker = extractors.calculate_total_extractors_needed()
        print(f"Total Extractors Needed: {total_extractors_needed}")
    except Exception as e:
        print(f"Error during Extractors & TechUpgrades integration: {e}")

if __name__ == "__main__":
    # Step 1: Test each module individually
    test_individual_modules()
    
    # Step 2: Perform integration tests
    test_integration()
