import os
from PyQt5.QtWidgets import (
    QMainWindow, QVBoxLayout, QWidget, QLabel, QComboBox, 
    QLineEdit, QPushButton, QProgressBar, QGridLayout, 
    QHBoxLayout, QSlider, QMessageBox, QCheckBox
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from root.data.recipes import Production_Chain
from root.Calculators.calculations import Calculator
from root.gui.live_update_window import LiveUpdateWindow



class Style:
    """A class for managing application styles using class variables."""

    # Primary colors
    primary_background = "#000000"
    button_background = "#9000FF"
    default_text_color = "#9000FF"
    white_text = "white"
    
    # Widget colors
    widget_background = "#000000"
    progress_bar_background = "#1e1e1e"
    progress_bar_border = "#9000FF"
    progress_bar_fill_color = "#9000FF"
    
    # Slider colors
    slider_handle_color = "#FF4500"
    slider_groove_color = "#808080"

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Production Calculator")
        self.setGeometry(100, 100, 800, 600)
        self.live_update_window = LiveUpdateWindow()
        # Use the centralized style for background color
        self.setStyleSheet(f"background-color: {Style.primary_background};")
        self.setup_ui()

    def setup_ui(self):
        self.container = QWidget(self)
        self.setCentralWidget(self.container)
        main_layout = QVBoxLayout(self.container)

        # Section 1: Product Selection and Target Input
        grid = QGridLayout()

        production_chain_instance = Production_Chain()
        products = production_chain_instance.production_chain.keys()

        # Product Selection Section
        product_layout = QHBoxLayout()
        self.product_label = QLabel("Select Product:", self)
        self.apply_styles(self.product_label, 12)
        product_layout.addWidget(self.product_label)

        self.product_dropdown = QComboBox(self)
        numbered_products = [f"{i + 1}: {product}" for i, product in enumerate(products)]
        self.product_dropdown.addItems(numbered_products)
        self.apply_styles(self.product_dropdown, bg_color=Style.primary_background)
        product_layout.addWidget(self.product_dropdown)
        main_layout.addLayout(product_layout)

        # Target Amount
        target_label = QLabel("Enter Target Amount:", self)
        self.apply_styles(target_label)
        grid.addWidget(target_label, 1, 0)

        self.target_input = QLineEdit(self)
        self.new_method()
        grid.addWidget(self.target_input, 1, 1)

        # Min Yield Input
        min_yield_label = QLabel("Enter Min Yield %:", self)
        self.apply_styles(min_yield_label)
        grid.addWidget(min_yield_label, 2, 0)

        self.min_yield_input = QLineEdit(self)
        self.apply_styles(self.min_yield_input, bg_color=Style.primary_background)
        grid.addWidget(self.min_yield_input, 2, 1)

        main_layout.addLayout(grid)

        # Section 2: Calculate Button and Progress Bar
        self.calculate_button = QPushButton("Calculate", self)
        self.apply_styles(self.calculate_button, bg_color=Style.button_background, color=Style.white_text)
        self.calculate_button.clicked.connect(self.handle_calculation)
        main_layout.addWidget(self.calculate_button, alignment=Qt.AlignCenter)

        self.progress_bar = QProgressBar(self)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setStyleSheet(
            f"QProgressBar {{background-color: {Style.progress_bar_background}; color: {Style.white_text}; "
            f"border: 1px solid {Style.progress_bar_border}; text-align: center;}}"
        )
        main_layout.addWidget(self.progress_bar, alignment=Qt.AlignCenter)

        # Section 3: Tech Dropdowns, Sliders for Beacons, etc.
        self.create_tech_dropdowns(main_layout)

    def new_method(self):
        self.apply_styles(self.target_input, bg_color=Style.primary_background)

    def apply_styles(self, widget, font_size=12, color=Style.default_text_color, bg_color=Style.widget_background):
        widget.setFont(QFont('Arial', font_size))
        widget.setStyleSheet(f"color: {color}; background-color: {bg_color};")

    def create_tech_dropdown(self, layout, label_text, options, row, col, dropdown_name=None):
        label = QLabel(label_text, self)
        self.apply_styles(label, 12)
        layout.addWidget(label, row, col)

        dropdown = QComboBox(self)
        dropdown.addItems(options)
        self.apply_styles(dropdown, bg_color=Style.primary_background)
        layout.addWidget(dropdown, row, col + 1)

        if dropdown_name:
            setattr(self, dropdown_name, dropdown)

    def create_beacon_settings(self, layout, label_text, max_value, row, col, slider_name=None):
        label = QLabel(label_text, self)
        self.apply_styles(label, 10)
        layout.addWidget(label, row, col)

        slider = QSlider(Qt.Horizontal, self)
        slider.setMinimum(0)
        slider.setMaximum(max_value - 1)
        slider.setTickPosition(QSlider.TicksBelow)
        slider.setTickInterval(1)
        layout.addWidget(slider, row, col + 1)

        value_label = QLabel("0", self)
        value_label.setStyleSheet(f"color: {Style.white_text};")
        slider.valueChanged.connect(lambda value: value_label.setText(str(value)))
        layout.addWidget(value_label, row, col + 2)

        if slider_name:
            setattr(self, slider_name, slider)

    def create_tech_dropdowns(self, main_layout):
        grid = QGridLayout()

        self.create_tech_dropdown(grid, "Beacon Tier Unlocked:", ["Tier 1", "Tier 2", "Tier 3"], 0, 0, 'beacon_tier_dropdown')
        self.create_tech_dropdown(grid, "Beacon for Extractors:", ["Speed", "Producer"], 1, 0, 'extractor_beacon_type_dropdown')
        self.create_tech_dropdown(grid, "Beacons for Producers:", ["Speed", "Producer"], 2, 0, 'producer_beacon_type_dropdown')

        self.create_beacon_settings(grid, "Beacon Quantity for Extractors:", 16, 3, 0, 'extractor_beacon_slider')
        self.create_beacon_settings(grid, "Beacon Quantity for Producers:", 32, 4, 0, 'producer_beacon_slider')

        self.create_tech_dropdown(grid, "Extraction Tech Tier:", ["Tier 1", "Tier 2", "Tier 3", "Tier 4", "Tier 5", "Tier 6"], 5, 0, 'extraction_tech_dropdown')
        self.create_tech_dropdown(grid, "Node Output Tech Tier:", ["Tier 1", "Tier 2", "Tier 3", "Tier 4", "Tier 5"], 6, 0, 'node_output_tech_dropdown')
        self.create_tech_dropdown(grid, "Edge Throughput:", ["Tier 1", "Tier 2", "Tier 3"], 7, 0, 'edge_throughput_dropdown')
        self.create_tech_dropdown(grid, "Energy Efficiency:", ["Tier 1", "Tier 2", "Tier 3", "Tier 4", "Tier 5", "Tier 6", "Tier 7", "Tier 8", "Tier 9", "Tier 10"], 8, 0, 'energy_efficiency_dropdown')

        main_layout.addLayout(grid)

    def collect_inputs(self):
        try:
            # Validate and parse Target Amount
            target_amount = self.target_input.text().strip()
            if not target_amount.isdigit() or int(target_amount) <= 0:
                raise ValueError("Target amount must be a positive integer greater than 0.")
            target_amount = int(target_amount)

            # Validate and parse Min Yield
            min_yield = float(self.min_yield_input.text().strip())
            if not (0 <= min_yield <= 100):
                raise ValueError("Min yield must be between 0 and 100.")

            # Collect dropdown and slider values
            beacon_tier = self.beacon_tier_dropdown.currentText()
            extractor_beacon_type = self.extractor_beacon_type_dropdown.currentText()
            producer_beacon_type = self.producer_beacon_type_dropdown.currentText()
            extraction_tech = self.extraction_tech_dropdown.currentText()
            node_output_tech = self.node_output_tech_dropdown.currentText()
            edge_throughput = self.edge_throughput_dropdown.currentText()
            energy_efficiency = self.energy_efficiency_dropdown.currentText()
            extractor_beacon_quantity = self.extractor_beacon_slider.value()
            producer_beacon_quantity = self.producer_beacon_slider.value()

            # Collect inputs into a dictionary
            self.user_inputs = {
                'product': self.product_dropdown.currentText(),
                'target_amount': target_amount,
                'min_yield': min_yield,
                'beacon_tier': beacon_tier,
                'extractor_beacon_type': extractor_beacon_type,
                'producer_beacon_type': producer_beacon_type,
                'extraction_tech': extraction_tech,
                'node_output_tech': node_output_tech,
                'edge_throughput': edge_throughput,
                'energy_efficiency': energy_efficiency,
                'extractor_beacon_quantity': extractor_beacon_quantity,
                'producer_beacon_quantity': producer_beacon_quantity,
            }

        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))

    def handle_calculation(self):
        # Collect inputs from the UI
        self.collect_inputs()

        # Create an instance of Calculator and start the calculation

        try:
            calculator = Calculator(self.user_inputs, progress_callback=self.update_progress_bar)
            result = calculator.start_calculation()

            # Display the result in the LiveUpdateWindow
            self.display_results(result)
        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {str(e)}")

    def display_results(self, result):
        # Show the LiveUpdateWindow to the user
        self.live_update_window.show()

        # Display max output
        if 'max_output' in result:
            self.live_update_window.update_variable("Max Output", result['max_output'])

        # Display extracted resources
        if 'extracted_resources' in result:
            for resource, amount in result['extracted_resources'].items():
                self.live_update_window.update_variable(f"Extracted {resource}", amount)

        # Display total extractors needed
        if 'extractors_needed' in result:
            for resource, num_extractors in result['extractors_needed'].items():
                self.live_update_window.update_variable(f"Extractors Needed for {resource}", num_extractors)

        # Display hierarchical recipe breakdown if available
        if 'hierarchical_breakdown' in result:
            for recipe, details in result['hierarchical_breakdown'].items():
                breakdown_details = " -> ".join(details)
                self.live_update_window.update_variable(f"Recipe: {recipe}", breakdown_details)
