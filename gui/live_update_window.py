from PyQt5.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QLabel
from PyQt5.QtCore import Qt
from root.gui.main_window import Style 

class LiveUpdateWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Live Update Window")
        self.setGeometry(300, 300, 400, 400)  # Adjusted height to fit multiple lines

        # Apply primary background color from Style class
        self.setStyleSheet(f"background-color: {Style.primary_background};")
