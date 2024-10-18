class ExtractorDebugWindow(MainWindow):
    """
    Custom window for debugging extractors. Extends the existing MainWindow.
    Allows dynamic inputs for extractor calculations.
    """
    def __init__(self, live_update_gui):
        super().__init__()
        self.live_update_gui = live_update_gui  # Reference to LiveUpdateWindow
        self.thread_executor = ThreadPoolExecutor(max_workers=4)  # Use thread pool for asynchronous tasks
        self.setup_ui()

    def setup_ui(self):
        super().setup_ui()
        self.setWindowTitle("Extractor Debug Tool")

        # Apply a drop shadow effect to buttons for better visual feedback
        shadow_effect = QGraphicsDropShadowEffect()
        shadow_effect.setBlurRadius(10)
        shadow_effect.setColor(QColor(50, 50, 50))
        shadow_effect.setOffset(3, 3)
        self.calculate_button.setGraphicsEffect(shadow_effect)

        # Connect Calculate Button to Run Extractor Calculations
        self.calculate_button.setText("Run Extractor Calculation")
        self.calculate_button.clicked.connect(self.run_extractor_debug)

    def paintEvent(self, event):
        """
        Draw visual indicators for data flow to show the process of sending data to different modules.
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Draw arrows to indicate data flow
        arrow_color = QColor(144, 0, 255)  # Purple color for arrows
        painter.setPen(QPen(arrow_color, 2, Qt.SolidLine))
        painter.setFont(QFont("Arial", 10, QFont.Bold))
        painter.drawLine(50, 150, 200, 150)  # Example arrow from GUI to TechUpgrades
        painter.drawText(110, 140, "Send to TechUpgrades")

        painter.drawLine(200, 150, 350, 150)  # Example arrow from TechUpgrades to Beacons
        painter.drawText(250, 140, "Send to Beacons")

        painter.drawLine(350, 150, 500, 150)  # Example arrow from Beacons to Extractors
        painter.drawText(400, 140, "Send to Extractors")

    def run_extractor_debug(self):
        """
        Use current GUI inputs to dynamically run extractor calculations and display results.
        """
        def execute_debug():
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

                # **Apply Tech Upgrades**
                tech_upgrades = TechUpgrades()
                try:
                    tech_upgrades.set_tech_levels_from_gui(inputs)
                    extraction_bonus = tech_upgrades.get_extraction_bonus()
                    if extraction_bonus is None:
                        raise ValueError("Extraction bonus is not correctly set from TechUpgrades.")
                except Exception as tech_error:
                    raise RuntimeError(f"Failed to apply tech settings: {str(tech_error)}")

                # **Apply Beacon Settings**
                beacons = Beacons()
                try:
                    beacons.set_beacon_settings(
                        beacon_tier=inputs.get('beacon_tier'),
                        extractor_type=inputs.get('extractor_beacon_type'),
                        producer_type=None,
                        extractor_qty=inputs.get('extractor_beacon_quantity'),
                        producer_qty=0
                    )
                except Exception as beacon_error:
                    raise RuntimeError(f"Failed to set beacon settings: {str(beacon_error)}")

                # **Initialize Extractors**
                try:
                    product = inputs['product'].split(": ", 1)[1]
                    target_amount = int(inputs['target_amount'])
                    min_yield = float(inputs['min_yield'])

                    extractors = Extractors(
                        product=product,
                        target_amount=target_amount,
                        min_yield=min_yield,
                        beacons_instance=beacons
                    )

                    # Apply Tech and Beacon Settings to Extractors
                    beacons.send_to_extractors(extractors)
                    extractors.set_tech_settings_from_data({
                        'extraction_bonus': extraction_bonus,
                        'node_output_multiplier': tech_upgrades.get_node_output_multiplier(),
                        'edge_throughput_limit': tech_upgrades.get_edge_throughput_limit()
                    })
                except Exception as extractor_error:
                    raise RuntimeError(f"Failed to initialize or configure Extractors: {str(extractor_error)}")

                # Debug Tracking & Execution
                log_data = {
                    "Inputs": {
                        "Product": product,
                        "Target Amount": target_amount,
                        "Min Yield": min_yield,
                        "Beacon Tier": inputs.get('beacon_tier'),
                        "Extractor Beacon Type": inputs.get('extractor_beacon_type'),
                        "Extraction Tech Level": tech_upgrades.extraction_tech_level,
                        "Node Output Tech": tech_upgrades.get_node_output_multiplier(),
                        "Edge Throughput": tech_upgrades.get_edge_throughput_limit(),
                        "Energy Efficiency": inputs.get('energy_efficiency'),
                    },
                    "Steps": []
                }

                # **Run Calculations**
                try:
                    max_output = extractors.calculate_max_output()
                    extractors_needed = extractors.calculate_total_extractors_needed()

                    # Log details
                    log_data["Steps"].append(f"Max Output Calculated: {max_output}")
                    log_data["Steps"].append(f"Extractors Needed: {extractors_needed}")

                except Exception as calc_error:
                    raise RuntimeError(f"Calculation failed: {str(calc_error)}")

                # Display Results in the Live Update Window
                self.live_update_gui.display_extractor_debug_data(log_data)

            except ValueError as input_error:
                handle_application_error(input_error)
                print(f"Input Error: {traceback.format_exc()}")
            except RuntimeError as runtime_error:
                handle_application_error(runtime_error)
                print(f"Calculation Error: {traceback.format_exc()}")
            except Exception as e:
                handle_application_error(e)
                print(f"Unexpected Error: {traceback.format_exc()}")

        # Run debug in a separate thread for responsiveness
        self.thread_executor.submit(execute_debug)




import sys
import os
import traceback
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QLabel, QVBoxLayout, QWidget,
    QPushButton, QMessageBox, QTableWidget, QTableWidgetItem, QGraphicsDropShadowEffect
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QPainter, QColor, QPen, QFont

# Import necessary modules for enhanced threading and performance
from concurrent.futures import ThreadPoolExecutor
import threading

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from root.resources.extractors import Extractors  
from root.resources.beacons import Beacons
from root.data.upgrades import TechUpgrades
from root.gui.main_window import MainWindow
from root.gui.live_update_window import LiveUpdateWindow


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
