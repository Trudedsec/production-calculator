import sys
import os
import traceback
from root.resources.extractors import Extractors
from root.resources.beacons import Beacons
from root.data.upgrades import TechUpgrades
from PyQt5.QtWidgets import QMessageBox, QApplication

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'root')))



def debug_extractors_process():
    """
    Comprehensive debug for the Extractors process, covering the entire setup from initialization to final output.
    """

    try:
        print("=== DEBUGGING EXTRACTORS PROCESS START ===")

        # Step 1: Initialize required objects with specific input values
        print("[INFO] Initializing input values...")

        # Inputs based on your requirements:
        user_inputs = {
            'product': "batteries",  # Product set to "batteries"
            'target_amount': 200,  # Target amount
            'min_yield': 50.0,  # Minimum yield per extractor (50%)
            'beacon_tier': "Tier 2",  # Use Tier 2 beacons
            'extractor_beacon_type': "Speed",  # Beacons enhance speed for extractors
            'extraction_tech': "Tier 5",  # Using Tier 5 extraction tech
            'node_output_tech': "Tier 4",  # High node output
            'edge_throughput': "Tier 2",  # Balanced throughput
            'energy_efficiency': "Tier 9",  # High energy efficiency
            'extractor_beacon_quantity': 2,  # 2 Tier 2 beacons
        }

        # Step 2: Set up Tech Upgrades
        print("[INFO] Setting up tech upgrades...")
        tech_upgrades = TechUpgrades()

        try:
            tech_upgrades.set_tech_levels_from_gui(user_inputs)
        except Exception as e:
            raise RuntimeError(f"[ERROR] Failed to set tech upgrades: {str(e)}")

        # Step 3: Initialize Extractors
        print("[INFO] Initializing Extractors...")
        try:
            extractors = Extractors(
                product=user_inputs['product'],
                target_amount=user_inputs['target_amount'],
                min_yield=user_inputs['min_yield']
            )
        except Exception as e:
            raise RuntimeError(f"[ERROR] Failed to initialize Extractors: {str(e)}")

        # Step 4: Set up Beacons
        print("[INFO] Setting up beacons...")
        try:
            beacons = Beacons()
            beacons.set_beacon_settings(
                beacon_tier=user_inputs.get('beacon_tier'),
                extractor_type=user_inputs.get('extractor_beacon_type'),
                extractor_qty=user_inputs.get('extractor_beacon_quantity'),
                producer_type=None,  # Producer type is irrelevant
                producer_qty=0  # Producer quantity set to 0
            )
            beacons.send_beacon_data_to_modules(extractors, None)
        except Exception as e:
            raise RuntimeError(f"[ERROR] Failed to set up Beacons: {str(e)}")

        # Step 5: Apply Tech Upgrades to Extractors
        print("[INFO] Applying tech upgrades to Extractors...")
        try:
            extractors.set_tech_settings(
                extraction_tech_level=tech_upgrades.extraction_tech_level,
                extraction_bonus=tech_upgrades.get_extraction_bonus(),
                node_output_multiplier=tech_upgrades.get_node_output_multiplier(),
                edge_throughput_limit=tech_upgrades.get_edge_throughput_limit()
            )
        except Exception as e:
            raise RuntimeError(f"[ERROR] Failed to apply tech settings to Extractors: {str(e)}")

        # Step 6: Calculate Maximum Output
        print("[INFO] Calculating maximum output...")
        try:
            max_output = extractors.calculate_max_output()
            print(f"[SUCCESS] Maximum Output Calculated: {max_output}")
        except ValueError as ve:
            raise RuntimeError(f"[ERROR] Calculation failed: {str(ve)}")
        except Exception as e:
            raise RuntimeError(f"[ERROR] Unexpected error during max output calculation: {str(e)}")

        # Step 7: Final Extraction Calculations
        print("[INFO] Calculating total extractors needed...")
        try:
            extractors_needed, data_tracker = extractors.calculate_total_extractors_needed()
            print(f"[SUCCESS] Extractors Needed: {extractors_needed}")
            print(f"[INFO] Extraction Data Tracker:")
            for key, value in data_tracker.items():
                print(f" - {key}: {value}")
        except Exception as e:
            raise RuntimeError(f"[ERROR] Failed during extractors needed calculation: {str(e)}")

        print("=== DEBUGGING EXTRACTORS PROCESS END ===")

    except Exception as e:
        exc_type, exc_value, exc_tb = sys.exc_info()
        last_traceback = traceback.extract_tb(exc_tb)[-1]
        file_path = last_traceback.filename
        line_number = last_traceback.lineno
        error_message = last_traceback.line
        
        tb_details = ''.join(traceback.format_exception(exc_type, exc_value, exc_tb))

        print(f"\n[CRITICAL ERROR] An unexpected error occurred:\n"
              f"File: {file_path}\nLine: {line_number}\nCode: {error_message}\n\n"
              f"Details:\n{tb_details}")

        # Use QMessageBox for GUI visibility if needed
        if QApplication.instance():
            QMessageBox.critical(None, "Debug Error",
                                 f"An unexpected error occurred:\n\n"
                                 f"File: {file_path}\nLine: {line_number}\n"
                                 f"Code: {error_message}\n\nDetails:\n{tb_details}")


if __name__ == "__main__":
    # Ensure QApplication instance for standalone testing
    app = QApplication(sys.argv)
    debug_extractors_process()
    sys.exit(app.exec_())
