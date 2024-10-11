from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QLabel, QComboBox, QLineEdit, QPushButton,
    QVBoxLayout, QGridLayout, QProgressBar, QDialog, QTextEdit, QWidget, QHBoxLayout, QFileDialog
)
import os
import sys
import time
from root.data.imglib import ImageLibrary  # Use the ImageLibrary class to manage images
from root.resources.beacons import Beacons
from root.resources.upgrades import TechUpgrades
from recipes import PRODUCTION_CHAIN
from root.data.resource_calculator import calculate_resources, calculate_extractor_and_producer_requirements

class ProductionCalculator(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Production Calculator")
        self.setGeometry(100, 100, 800, 600)
        self.setStyleSheet("background-color: #000000;")
        self.layout = QVBoxLayout()

        self.beacon = Beacons()
        self.tech_upgrades = TechUpgrades()
        self.image_library = ImageLibrary()  # Initialize the image library

        self.product_var = None
        self.target_amount_var = None
        self.game_directory = None

        self.setup_gui()
        container = QWidget()
        container.setLayout(self.layout)
        self.setCentralWidget(container)

    def setup_gui(self):
        main_layout = QVBoxLayout()

        # Game Directory Input
        top_layout = QGridLayout()
        top_layout.setSpacing(10)
        
        # Game Directory Selection
        label = QLabel("Game Directory:")
        label.setStyleSheet("color: #9228D5; background-color: #000000; font-size: 14px; font-weight: bold;")
        top_layout.addWidget(label, 0, 0)

        self.directory_button = QPushButton("Select Game Directory")
        self.directory_button.setStyleSheet("background-color: #1e1e1e; color: white; border: 1px solid #9228D5;")
        self.directory_button.clicked.connect(self.select_game_directory)
        top_layout.addWidget(self.directory_button, 0, 1)

        # Product Selection Dropdown
        label = QLabel("Select Product:")
        label.setStyleSheet("color: #9228D5; background-color: #000000; font-size: 14px; font-weight: bold;")
        top_layout.addWidget(label, 1, 0)

        products = [f"{i + 1}: {product}" for i, product in enumerate(PRODUCTION_CHAIN.keys())]
        self.product_var = QComboBox()
        self.product_var.setStyleSheet("background-color: #1e1e1e; color: white; border: 1px solid #9228D5;")
        self.product_var.addItems(products)
        top_layout.addWidget(self.product_var, 1, 1)

        # Target Amount Entry
        label = QLabel("Enter Target Amount:")
        label.setStyleSheet("color: #9228D5; background-color: #000000; font-size: 14px; font-weight: bold;")
        top_layout.addWidget(label, 2, 0)

        self.target_amount_var = QLineEdit()
        self.target_amount_var.setStyleSheet("background-color: #1e1e1e; color: white; border: 1px solid #9228D5;")
        top_layout.addWidget(self.target_amount_var, 2, 1)

        # Minimum Yield Percentage Entry
        label = QLabel("Enter Minimum Yield Percentage:")
        label.setStyleSheet("color: #9228D5; background-color: #000000; font-size: 14px; font-weight: bold;")
        top_layout.addWidget(label, 3, 0)

        self.min_yield_var = QLineEdit()
        self.min_yield_var.setPlaceholderText("Enter a percentage (e.g., 75)")
        self.min_yield_var.setStyleSheet("background-color: #1e1e1e; color: white; border: 1px solid #9228D5;")
        top_layout.addWidget(self.min_yield_var, 3, 1)

        # Beacon Tier Selection Dropdown
        label = QLabel("Select Beacon Tier:")
        label.setStyleSheet("color: #9228D5; background-color: #000000; font-size: 14px; font-weight: bold;")
        top_layout.addWidget(label, 4, 0)

        self.beacon_tier_var = QComboBox()
        self.beacon_tier_var.addItems(["I", "II", "III"])
        self.beacon_tier_var.setStyleSheet("background-color: #1e1e1e; color: white; border: 1px solid #9228D5;")
        top_layout.addWidget(self.beacon_tier_var, 4, 1)

        # Beacon Type Selection Dropdown
        label = QLabel("Select Beacon Type:")
        label.setStyleSheet("color: #9228D5; background-color: #000000; font-size: 14px; font-weight: bold;")
        top_layout.addWidget(label, 5, 0)

        self.beacon_type_var = QComboBox()
        self.beacon_type_var.addItems(["Speed Beacon", "Production Beacon"])
        self.beacon_type_var.setStyleSheet("background-color: #1e1e1e; color: white; border: 1px solid #9228D5;")
        top_layout.addWidget(self.beacon_type_var, 5, 1)

        # Centered Calculate Button and Progress Bar
        button_layout = QHBoxLayout()
        self.calculate_button = QPushButton("Calculate")
        self.calculate_button.setStyleSheet("background-color: #9228D5; color: white; font-size: 12px; padding: 5px;")
        self.calculate_button.clicked.connect(self.calculate_production)
        button_layout.addStretch(1)
        button_layout.addWidget(self.calculate_button)
        button_layout.addStretch(1)

        # Progress bar directly below the button
        self.progress = QProgressBar()
        self.progress.setFixedWidth(200)
        self.progress.setStyleSheet("QProgressBar {background-color: #1e1e1e; color: white; border: 1px solid #9228D5; text-align: center;}")
        button_layout.addWidget(self.progress)

        # Add everything to the main layout
        main_layout.addLayout(top_layout)
        main_layout.addLayout(button_layout)
        self.layout.addLayout(main_layout)


    def select_game_directory(self):
    # Open a file dialog for the user to select the base game directory (incremental-factory)
        base_directory = QFileDialog.getExistingDirectory(self, "Select Game Directory (incremental-factory)")

        if base_directory:
            self.image_library.set_game_directory(base_directory)

        # Dynamically generate the list of required images from the recipes file
        required_images = [item.lower().replace(' ', '_') for item in PRODUCTION_CHAIN.keys()]

        # Check if the images are present in the specified game directory
        self.image_library.ensure_images(required_images)

        # Update the dropdown icons with images
        for i, product in enumerate(PRODUCTION_CHAIN.keys()):
            icon = self.image_library.get_image(product.lower().replace(' ', '_'))
            if icon:
                self.product_var.setItemIcon(i, icon)



    def calculate_production(self):
        selected_product = self.product_var.currentText().split(": ", 1)[1]
        target_amount = self.target_amount_var.text()

        if not target_amount.isdigit():
            self.show_error_message("Please enter a valid number for the target amount.")
            return

        target_amount = int(target_amount)
        self.progress.setValue(0)

        for i in range(100):
            time.sleep(0.005)
            self.progress.setValue(i + 1)

        resources = calculate_resources(target_amount, selected_product, PRODUCTION_CHAIN)
        extractors_table, producers_table = calculate_extractor_and_producer_requirements(resources)

        self.display_results(selected_product, extractors_table, producers_table)

    def display_results(self, product_name, extractors_table, producers_table):
        output_window = QDialog(self)
        output_window.setWindowTitle(f"Production Chain for {product_name}")
        output_window.setStyleSheet("background-color: #000000;")

        layout = QVBoxLayout()
        self.add_result_section(layout, "Extractors Table", extractors_table)
        self.add_result_section(layout, "Producers Table", producers_table)

        output_window.setLayout(layout)
        output_window.exec_()

    def add_result_section(self, layout, title, content):
        label = QLabel(title)
        label.setStyleSheet("background-color: #00C880; color: white; font-size: 14px; font-weight: bold;")
        layout.addWidget(label)

        text_edit = QTextEdit()
        text_edit.setStyleSheet("background-color: #000000; color: white;")
        text_edit.setText(str(content))
        layout.addWidget(text_edit)

def main():
    app = QApplication(sys.argv)
    window = ProductionCalculator()
    window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
