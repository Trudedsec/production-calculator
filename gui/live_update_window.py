from PyQt5.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QLabel
from PyQt5.QtCore import Qt
from root.gui.main_window import Style 
import sys
import os


sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

class LiveUpdateWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Live Update Window")
        self.setGeometry(300, 300, 400, 400)  # Adjusted height to fit multiple lines

        # Apply primary background color from Style class
        self.setStyleSheet(f"background-color: {Style.primary_background};")

        # Create the main widget and layout
        self.central_widget = QWidget(self)
        self.layout = QVBoxLayout(self.central_widget)
        self.setCentralWidget(self.central_widget)


        self.current_state = {}  
        self.labels = {}         

    def update_variable(self, var_name, new_value):
        """
        Update or add a new variable to the display only if the value has changed.
        """
        # Check if the value has changed or is new
        if var_name not in self.current_state or self.current_state[var_name] != new_value:
            self.current_state[var_name] = new_value  # Update the stored state


            if var_name not in self.labels:

                self.labels[var_name] = QLabel(self)
                self.labels[var_name].setStyleSheet(f"color: {Style.default_text_color};")  
                self.layout.addWidget(self.labels[var_name])


            self.labels[var_name].setText(f"{var_name}: {new_value}")
