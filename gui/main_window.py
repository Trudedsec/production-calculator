from PyQt5.QtWidgets import (
    QMainWindow, QVBoxLayout, QWidget, QLabel, QComboBox, 
    QLineEdit, QPushButton, QProgressBar, QGridLayout, 
    QHBoxLayout, QSlider, QMessageBox
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont
from root.data.recipes import Production_Chain
from root.data.calculations import Calculator


class Style:
    """A class for managing application styles."""
    
    @staticmethod
    def primary_background():
        return "#000000"  
    
    @staticmethod
    def button_background():
        return "#9000FF"  
    
    @staticmethod
    def default_text_color():
        return "#9000FF"  
    
    @staticmethod
    def white_text():
        return "white"  
    
    @staticmethod
    def widget_background():
        return "#000000"  
    
    @staticmethod
    def progress_bar_background():
        return "#1e1e1e"  
    
    @staticmethod
    def progress_bar_border():
        return "#9000FF" 
    
    def progress_bar_fill_color():
        """Return the color for the filled part of the progress bar."""
        return "#9000FF"  

    @staticmethod
    def slider_handle_color():
        """Return the color for the slider handle."""
        return "#FF4500"  

    @staticmethod
    def slider_groove_color():
        """Return the color for the slider groove (track)."""
        return "#808080"  

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Production Calculator")
        self.setGeometry(100, 100, 800, 600)
        
        # Use the centralized style for background color
        self.setStyleSheet(f"background-color: {Style.primary_background()};")
        self.setup_ui()
        self.progress_value = 0  # Initial progress value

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
        self.apply_styles(self.product_dropdown, bg_color=Style.primary_background())
        product_layout.addWidget(self.product_dropdown)
        main_layout.addLayout(product_layout)

        # Target Amount
        target_label = QLabel("Enter Target Amount:", self)
        self.apply_styles(target_label)
        grid.addWidget(target_label, 1, 0)

        self.target_input = QLineEdit(self)
        self.apply_styles(self.target_input, bg_color=Style.primary_background())
        grid.addWidget(self.target_input, 1, 1)

        # New Input for Min_Yield
        min_yield_label = QLabel("Enter Min Yield %:", self)
        self.apply_styles(min_yield_label)
        grid.addWidget(min_yield_label, 2, 0)

        self.min_yield_input = QLineEdit(self)
        self.apply_styles(self.min_yield_input, bg_color=Style.primary_background())
        grid.addWidget(self.min_yield_input, 2, 1)

        main_layout.addLayout(grid)

        # Section 2: Calculate Button and Progress Bar
        calc_layout = QVBoxLayout()
        self.calculate_button = QPushButton("Calculate", self)
        self.apply_styles(self.calculate_button, bg_color=Style.button_background(), color=Style.white_text())
        self.calculate_button.clicked.connect(self.start_calculation)
        calc_layout.addWidget(self.calculate_button, alignment=Qt.AlignCenter)

        self.progress_bar = QProgressBar(self)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setStyleSheet(
            f"QProgressBar {{background-color: {Style.progress_bar_background()}; color: {Style.white_text()}; "
            f"border: 1px solid {Style.progress_bar_border()}; text-align: center;}}"
        )
        calc_layout.addWidget(self.progress_bar, alignment=Qt.AlignCenter)
        main_layout.addLayout(calc_layout)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_progress)

        # Section 3: Tech Dropdowns, Sliders for Beacons, etc.
        self.create_tech_dropdowns(main_layout)

    def apply_styles(self, widget, font_size=12, color=Style.default_text_color(), bg_color=Style.widget_background()):
        """Apply styles to widgets using the centralized style."""
        widget.setFont(QFont('Arial', font_size))
        widget.setStyleSheet(f"color: {color}; background-color: {bg_color};")

    def create_tech_dropdown(self, layout, label_text, options, row, col, dropdown_name=None):
        """Creates a dropdown for selecting technology tiers."""
        label = QLabel(label_text, self)
        self.apply_styles(label, 12)
        layout.addWidget(label, row, col)

        dropdown = QComboBox(self)
        dropdown.addItems(options)
        self.apply_styles(dropdown, bg_color=Style.primary_background())
        layout.addWidget(dropdown, row, col + 1)

        if dropdown_name:
            setattr(self, dropdown_name, dropdown)

    def create_beacon_settings(self, layout, label_text, max_value, row, col, slider_name=None):
        """Create settings for beacon quantities with sliders and labels."""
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
        value_label.setStyleSheet(f"color: {Style.white_text()};")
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

    def start_calculation(self):
        """Start the progress and calculation process using the external module."""
        
        try:
            # Collect the user inputs
            self.collect_inputs()

            # Create an instance of the Calculator class from the new module
            calculator = Calculator(self.user_inputs)

            # Perform the calculation and get the result
            result = calculator.start_calculation()

            # Display the result to the user in case of successful calculation
            QMessageBox.information(self, "Calculation Complete", f"Calculation Result: {result}")
        
        except ValueError as ve:
            # Handle value errors (e.g., invalid numerical inputs)
            QMessageBox.warning(self, "Input Error", f"Invalid input: {str(ve)}")
        
        except Exception as e:
            # Handle unexpected errors, without closing the application
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {str(e)}")


    def collect_inputs(self):
        """Collect and validate user inputs."""
        try:
            product = self.product_dropdown.currentText()
            
            # Ensure target amount is a valid integer
            target_amount = int(self.target_input.text())
            if target_amount <= 0:
                raise ValueError("Target amount must be greater than 0.")
            
            # Ensure min yield is a valid float
            min_yield = float(self.min_yield_input.text())
            if not (0 <= min_yield <= 100):
                raise ValueError("Min yield must be between 0 and 100.")
            
            # Collect other inputs
            beacon_tier = self.beacon_tier_dropdown.currentText()
            extractor_beacon_type = self.extractor_beacon_type_dropdown.currentText()
            producer_beacon_type = self.producer_beacon_type_dropdown.currentText()
            extraction_tech_tier = self.extraction_tech_dropdown.currentText()
            node_output_tech_tier = self.node_output_tech_dropdown.currentText()
            edge_throughput = self.edge_throughput_dropdown.currentText()
            energy_efficiency = self.energy_efficiency_dropdown.currentText()
            extractor_beacon_quantity = self.extractor_beacon_slider.value()
            producer_beacon_quantity = self.producer_beacon_slider.value()

            # Store the collected data in a dictionary
            self.user_inputs = {
                'product': product,
                'target_amount': target_amount,
                'min_yield': min_yield,
                'beacon_tier': beacon_tier,
                'extractor_beacon_type': extractor_beacon_type,
                'producer_beacon_type': producer_beacon_type,
                'extractor_beacon_quantity': extractor_beacon_quantity,
                'producer_beacon_quantity': producer_beacon_quantity,
                'extraction_tech_tier': extraction_tech_tier,
                'node_output_tech_tier': node_output_tech_tier,
                'edge_throughput': edge_throughput,
                'energy_efficiency': energy_efficiency
            }
            
        except ValueError as ve:
            # Catch invalid input errors and raise them so they can be handled in start_calculation
            raise ve


    def update_progress(self):
        """Increment the progress bar and trigger the final calculation at 100%."""
        self.progress_value += 5
        self.progress_bar.setValue(self.progress_value)
        self.progress_bar.setStyleSheet(
        f"QProgressBar::chunk {{ background-color: {Style.progress_bar_fill_color()}; }}"
        )

        if self.progress_value >= 100:
            self.timer.stop()
            self.final_calculation()

    def final_calculation(self):
        """Perform final calculations after progress completes."""
        try:
            target_amount = int(self.target_input.text())
            min_yield = float(self.min_yield_input.text())
            result = target_amount * (min_yield / 100)
            QMessageBox.information(self, "Calculation Complete", f"Calculation Result: {result}")
        except ValueError:
            QMessageBox.warning(self, "Input Error", "Please enter valid numerical values.")
