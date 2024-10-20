import sys
import os
from PyQt5.QtWidgets import QApplication, QLabel, QMainWindow, QVBoxLayout, QWidget, QGridLayout
from PyQt5.QtGui import QPixmap, QIcon

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from root.data.imglib import ImageLibrary

class ImageWindow(QMainWindow):
    def __init__(self, image_library):
        super().__init__()
        self.load_styles()
        self.setWindowTitle("Image Display Window")
        self.setGeometry(100, 100, 800, 600)

        # Create a central widget and layout
        central_widget = QWidget(self)
        layout = QGridLayout(central_widget)

        # Set the central widget
        self.setCentralWidget(central_widget)

        # Add images to the layout
        row, col = 0, 0
        for idx, image_name in enumerate(image_library.image_mapping.keys()):
            col = idx % 5
            row = idx // 5
            icon = image_library.get_image(image_name)
            pixmap = icon.pixmap(48, 48) if isinstance(icon, QIcon) else icon

            if pixmap and not pixmap.isNull():
                label = QLabel(self)
                label.setPixmap(pixmap)
                layout.addWidget(label, row, col)

    def load_styles(self):
        """Loads the CSS file and sets it as the stylesheet."""
        css_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'root', 'gui', 'style.css'))
        if os.path.exists(css_path):
            with open(css_path, 'r') as file:
                css_content = file.read()
                print("Loaded CSS Content:")
                print(css_content)  # To verify the contents
                self.setStyleSheet(css_content)
        else:
            print(f"CSS file not found at {css_path}")

if __name__ == "__main__":
    app = QApplication(sys.argv)

    # Create an instance of ImageLibrary and set the directory
    image_library = ImageLibrary()
    assets_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', ''))
    if not os.path.exists(assets_path):
        print(f"Assets directory does not exist: {assets_path}")
    else:
        image_library.set_game_directory(assets_path)
window = ImageWindow(image_library)
window.show()

sys.exit(app.exec_())
