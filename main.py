import sys
import os
import traceback

from PyQt5.QtWidgets import (QApplication, QMainWindow, QLabel, QVBoxLayout, QWidget,
QMessageBox, QTableWidget, QTableWidgetItem, QGraphicsDropShadowEffect, QProgressBar
)

from PyQt5.QtCore import Qt, QMetaObject, Q_ARG
from PyQt5.QtGui import QPainter, QColor, QPen, QFont 
from concurrent.futures import ThreadPoolExecutor
from PyQt5.QtWebEngineWidgets import QWebEngineView

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from main import format_file_structure
from root.gui.main_window import MainWindow
from root.gui.live_update_window import LiveUpdateWindow
from root.Calculators.calculations import Calculator
from PyQt5.QtCore import pyqtSignal, QObject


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
        "        └── calculations.py",
        "        └── production_calculator.py",
        "        └── resource_calculator.py",
        "    |--data",
        "        └── assets",
        "        └── beacons.py",
        "        └── Flowmap.drawio",
        "        └── imglib.py",
        "        └── Map.dot",
        "        └── production_data.py",
        "        └── recipes.py",
        "        └── upgrades.py",
        "    |--gui",
        "        └── live_update_window.py",
        "        └── main_window.py",
        "        └── style.css",
        "        └── table_view.py",
        "        └── utils.py",
        "        └── visualization.py",
        "    |--resources",
        "        └── extractors.py",
        "        └── nodes.py",
        "        └── Producers.py",
        "        └── __init__.py",
        "    |--zebug",
        "        └── Bacon.py",
        "        └── Ext_T.py",
        "        └── Ext2_T.py",
        "        └── extcal.py",
        "        └── imglibTest.py",
        "        └── MaxX_Te.py",
        "        └── Sputnik.py",
        "        └── test.py",
        "    └── main.py"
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
    tb_details = traceback.format_exc()
    exc_type, exc_value, exc_tb = sys.exc_info()
    last_traceback = traceback.extract_tb(exc_tb)[-1]
    file_path = last_traceback.filename
    line_number = last_traceback.lineno
    error_message = last_traceback.line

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
    def __init__(self, live_update_gui):
        super().__init__()
        self.live_update_gui = live_update_gui
        self.thread_executor = ThreadPoolExecutor(max_workers=4)
        self.setup_ui()

    def setup_ui(self):
        super().setup_ui()
        self.setWindowTitle("Extractor Debug Tool")

        shadow_effect = QGraphicsDropShadowEffect()
        shadow_effect.setBlurRadius(10)
        shadow_effect.setColor(QColor(50, 50, 50))
        shadow_effect.setOffset(3, 3)
        self.calculate_button.setGraphicsEffect(shadow_effect)

        self.calculate_button.setText("Run Extractor Calculation")
        self.calculate_button.clicked.connect(self.run_extractor_debug)


        self.progress_bar = QProgressBar(self)
        self.progress_label = QLabel(self)
        self.progress_label.setText("Progress: 0%")
        layout = QVBoxLayout()
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.progress_label)
        central_widget = QWidget()
        central_widget.setLayout(layout)
        self.setCentralWidget(central_widget)

class ExtractorDebugWindow(MainWindow):
    # Define signals to update the GUI safely from a worker thread
    progress_signal = pyqtSignal(str, int)

    def __init__(self, live_update_gui):
        super().__init__()
        self.live_update_gui = live_update_gui
        self.thread_executor = ThreadPoolExecutor(max_workers=4)
        self.setup_ui()

        # Connect the signals to the respective slots (methods that update the GUI)
        self.progress_signal.connect(self.update_progress)

    def run_extractor_debug(self):
        def execute_debug():
            try:
                self.collect_inputs()
                inputs = self.user_inputs

                expected_keys = ['product', 'target_amount', 'min_yield', 'beacon_tier',
                                 'extractor_beacon_type', 'extraction_tech', 'node_output_tech',
                                 'edge_throughput', 'energy_efficiency', 'extractor_beacon_quantity']
                missing_keys = [key for key in expected_keys if key not in inputs or inputs[key] is None]
                if missing_keys:
                    raise ValueError(f"Missing required inputs: {', '.join(missing_keys)}")

                # Pass a lambda function that emits the signal as the callback to `Calculator`
                calculator = Calculator(inputs, progress_callback=lambda status, progress: self.progress_signal.emit(status, progress))
                results = calculator.start_calculation()
                log_data = {"Inputs": inputs, "Results": results, "Steps": results.get("steps", [])}

                # Emit signal to display results on the main thread
                self.progress_signal.emit("Calculation complete", 100)
                self.live_update_gui.display_extractor_debug_data(log_data)

            except ValueError as input_error:
                handle_application_error(input_error)
            except RuntimeError as runtime_error:
                handle_application_error(runtime_error)
            except Exception as e:
                handle_application_error(e)

        self.thread_executor.submit(execute_debug)

    def update_progress(self, status, progress_value):
        """
        Update the progress bar in the GUI.
        This method will be called from the Calculator via progress_signal.
        """
        if hasattr(self, 'progress_label'):
            self.progress_bar.setValue(progress_value)
            self.progress_label.setText(f"{status} ({progress_value}%)")
        else:
            handle_application_error(AttributeError("'ExtractorDebugWindow' object has no attribute 'progress_label'"))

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
        steps = log_data.get("Steps", [])
        self.process_table.setRowCount(len(steps))
        row = 0
        for step in steps:
            self.process_table.setItem(row, 0, QTableWidgetItem(step))
            row += 1


if __name__ == "__main__":
    app = QApplication(sys.argv)
    live_update_gui = LiveUpdateWindow()
    live_update_gui.show()

    main_gui = ExtractorDebugWindow(live_update_gui)
    main_gui.show()

    sys.exit(app.exec_())
