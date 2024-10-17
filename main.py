import sys
import os
import traceback
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QLabel, QVBoxLayout, QWidget,
    QPushButton, QMessageBox, QTableWidget, QTableWidgetItem
)
from PyQt5.QtCore import Qt

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from root.resources.extractors import Extractors  
from root.resources.beacons import Beacons
from root.data.upgrades import TechUpgrades
from root.gui.main_window import MainWindow

def format_file_structure(error_file_path, error_line_number):
    """
    Generate a visual representation of the project structure and highlight the file and line.
    """
    error_file_name = os.path.basename(error_file_path)
    highlighted_structure = []

    # Actual project structure
    structure = [
        "/Factory CalcMk2",
        "    |--Calculators",
        "         └──production_calculator.py",
        "         └──resource_calculator.py",
        "    |--data",
        "         └──calculations.py",
        "         └──imglib.py",
        "         └──production_data.py",
        "         └──recipes.py",
        "         └──upgrades.py",
        "    |--gui",
        "         └──live_update_window.py",
        "         └──main_window.py",
        "         └──table_view.py",
        "         └──utils.py",
        "         └──visualization.py",
        "    |--resources",
        "         └──beacons.py",
        "         └──extractors.py",
        "         └──nodes.py",
        "         └──Producers.py",
        "    |--zebug",
        "         └──Bacon.py",
        "         └──Ext_T.py",
        "         └──Sputnik.py",
        "         └──test.py",
        "    └──main.py"
    ]

    # Highlight the specific file and append the line information
    for line in structure:
        if error_file_name in line:
            highlighted_line = f"{line}  <-- Error at line {error_line_number}"
            highlighted_structure.append(highlighted_line)
        else:
            highlighted_structure.append(line)

    return '\n'.join(highlighted_structure)

def handle_application_error(e):
    """
    Enhanced error handling to display detailed error information.
    """
    exc_type, exc_value, exc_tb = sys.exc_info()
    last_traceback = traceback.extract_tb(exc_tb)[-1]
    file_path = last_traceback.filename
    line_number = last_traceback.lineno
    error_message = last_traceback.line

    tb_details = ''.join(traceback.format_exception(exc_type, exc_value, exc_tb))
    formatted_path = format_file_structure(file_path, line_number)

    QMessageBox.critical(None, "Application Error",
                         f"An unexpected error occurred:\n\n"
                         f"Error: {str(e)}\n"
                         f"File: {file_path}\n"
                         f"Line: {line_number}\n"
                         f"Code: {error_message.strip()}\n\n"
                         f"{formatted_path}\n\n"
                         f"Details:\n{tb_details}")

class ExtractorDebugWindow(MainWindow):
    """
    Custom window for debugging extractors. Extends the existing MainWindow.
    Allows dynamic inputs for extractor calculations.
    """
    def __init__(self, live_update_gui):
        super().__init__()
        self.live_update_gui = live_update_gui  # Reference to LiveUpdateWindow
        self.setup_ui()

    def setup_ui(self):
        super().setup_ui()
        self.setWindowTitle("Extractor Debug Tool")

        # Connect Calculate Button to Run Extractor Calculations
        self.calculate_button.setText("Run Extractor Calculation")
        self.calculate_button.clicked.connect(self.run_extractor_debug)

    def run_extractor_debug(self):
        """
        Use current GUI inputs to dynamically run extractor calculations and display results.
        """
        try:
            # Step 1: Collect inputs from the GUI
            self.collect_inputs()

            # Validate inputs before proceeding
            expected_keys = ['product', 'target_amount', 'min_yield', 'beacon_tier', 'extractor_beacon_type', 
                            'extraction_tech', 'node_output_tech', 'edge_throughput', 'energy_efficiency', 'extractor_beacon_quantity']
            missing_keys = [key for key in expected_keys if key not in self.user_inputs or self.user_inputs[key] is None]
            if missing_keys:
                raise ValueError(f"Missing required inputs: {', '.join(missing_keys)}")

            inputs = self.user_inputs

            # Initialize the Extractors class with values from the GUI
            try:
                product = inputs['product'].split(": ", 1)[1]
                target_amount = int(inputs['target_amount'])
                min_yield = float(inputs['min_yield'])

                # Step 2: Initialize Extractors
                extractors = Extractors(
                    product=product,
                    target_amount=target_amount,
                    min_yield=min_yield
                )
            except KeyError as ke:
                raise ValueError(f"Missing input: {str(ke)}")
            except ValueError as ve:
                raise ValueError("Invalid product or data format. Please check your inputs.")

            # **Ensure Beacons and Tech Upgrades** are properly configured
            beacons = Beacons()
            tech_upgrades = TechUpgrades()

            # Apply beacon settings from GUI inputs
            try:
                beacons.set_beacon_settings(
                    beacon_tier=inputs.get('beacon_tier'),
                    extractor_type=inputs.get('extractor_beacon_type'),
                    producer_type=None,
                    extractor_qty=inputs.get('extractor_beacon_quantity'),
                    producer_qty=0  # Not needed for this configuration
                )
                beacons.send_beacon_data_to_modules(extractors, None)
            except Exception as beacon_error:
                raise RuntimeError(f"Failed to set beacon settings: {str(beacon_error)}")

            # **Apply tech upgrades based on GUI selections**
            try:
                # Adding explicit set up call
                tech_upgrades.set_tech_levels_from_gui(inputs)
                extraction_bonus = tech_upgrades.get_extraction_bonus()
                if extraction_bonus is None:
                    raise ValueError("Extraction bonus is not correctly set from TechUpgrades.")

                extractors.set_tech_settings(
                    extraction_tech_level=tech_upgrades.extraction_tech_level,
                    extraction_bonus=extraction_bonus,
                    node_output_multiplier=tech_upgrades.get_node_output_multiplier(),
                    edge_throughput_limit=tech_upgrades.get_edge_throughput_limit()
                )
            except Exception as tech_error:
                raise RuntimeError(f"Failed to apply tech settings to Extractors: {str(tech_error)}")

            # Debug Tracking & Execution
            log_data = {
                "Inputs": {
                    "Product": product,
                    "Target Amount": target_amount,
                    "Min Yield": min_yield,
                    "Beacon Tier": inputs.get('beacon_tier'),
                    "Extractor Beacon Type": inputs.get('extractor_beacon_type')
                },
                "Steps": []
            }

            # **Run Calculations**
            try:
                max_output = extractors.calculate_max_output()
                extractors_needed, data_tracker = extractors.calculate_total_extractors_needed()

                # Log details
                log_data["Steps"].append(f"Max Output Calculated: {max_output}")
                log_data["Steps"].append(f"Extractors Needed: {extractors_needed}")
                for key, value in data_tracker.items():
                    log_data["Steps"].append(f"{key}: {value}")

            except Exception as calc_error:
                raise RuntimeError(f"Calculation failed: {str(calc_error)}")

            # Display Results in the Live Update Window
            self.live_update_gui.display_extractor_debug_data(log_data)

        except ValueError as input_error:
            QMessageBox.warning(self, "Input Error", f"Invalid input: {str(input_error)}")
            print(f"Input Error: {traceback.format_exc()}")
        except RuntimeError as runtime_error:
            QMessageBox.critical(self, "Calculation Error", f"An error occurred during calculations: {str(runtime_error)}")
            print(f"Calculation Error: {traceback.format_exc()}")
        except Exception as e:
            print(f"Unexpected Error: {traceback.format_exc()}")



class LiveUpdateWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Extractor Debug Dashboard")
        self.setGeometry(300, 300, 800, 600)

        # Main widget and layout
        self.central_widget = QWidget(self)
        self.layout = QVBoxLayout(self.central_widget)
        self.setCentralWidget(self.central_widget)

        # Table 1 for Input Variables
        self.input_table = QTableWidget(self)
        self.input_table.setColumnCount(2)  # "Variable", "Value"
        self.input_table.setHorizontalHeaderLabels(["Variable", "Value"])
        self.layout.addWidget(QLabel("Input Variables"), alignment=Qt.AlignCenter)
        self.layout.addWidget(self.input_table)

        # Table 2 for Step-by-Step Operations
        self.process_table = QTableWidget(self)
        self.process_table.setColumnCount(1)  # Just the operations
        self.process_table.setHorizontalHeaderLabels(["Steps and Results"])
        self.layout.addWidget(QLabel("Extraction Steps"), alignment=Qt.AlignCenter)
        self.layout.addWidget(self.process_table)

    def display_extractor_debug_data(self, log_data):
        """
        Populate tables based on log data.
        """
        # Populate Input Variables Table
        self.input_table.setRowCount(len(log_data["Inputs"]))
        row = 0
        for key, value in log_data["Inputs"].items():
            self.input_table.setItem(row, 0, QTableWidgetItem(key))
            self.input_table.setItem(row, 1, QTableWidgetItem(str(value)))
            row += 1

        # Populate Steps and Results Table
        self.process_table.setRowCount(len(log_data["Steps"]))
        row = 0
        for step in log_data["Steps"]:
            self.process_table.setItem(row, 0, QTableWidgetItem(step))
            row += 1

def run_extractor_debug():
    """
    Main function to initialize and run the debug environment.
    """
    app = QApplication(sys.argv)
    live_update_gui = LiveUpdateWindow()
    live_update_gui.show()

    main_gui = ExtractorDebugWindow(live_update_gui)
    main_gui.show()

    sys.exit(app.exec_())

if __name__ == "__main__":
    run_extractor_debug()
