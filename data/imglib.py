import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from PyQt5.QtWidgets import QApplication, QLabel, QMainWindow, QVBoxLayout, QWidget, QGridLayout
import PyQt5.QtCore as Qt
from PyQt5.QtGui import QPixmap, QIcon
from root.data.recipes import Production_Chain

class ImageLibrary:
    def __init__(self):
        self.game_directory = None
        self.image_mapping = {}
        self.special_case_mapping = self.generate_special_case_mapping()
        self.generate_image_mapping()

    def set_game_directory(self, base_directory):
        # INFO: Set the game directory to the specified assets directory.
        self.game_directory = base_directory
        if not os.path.exists(self.game_directory):
            print(f"Assets directory does not exist: {self.game_directory}")
            self.game_directory = None

    def generate_special_case_mapping(self):
        # NOTE: Defines the special case mappings for image files that do not follow the standard naming convention.
        return {
            'aluminum': 'aluminium-48.png',
            'ap_material': 'apMaterial-96.png',
            'batteries': 'battery-48.png',
            'drone': 'drone-96.png',
            'germanium': 'germanium-96.png',
            'germanium_sulfide': 'germaniumSulfide-96.png',
            'graphene': 'graphene-96.png',
            'heat_sink': 'heatsink-96.png',
            'hg_copper_cables': 'hgCopperCables-96.png',
            'hg_copper_plates': 'hgCopperPlate-96.png',
            'metal_gate': 'metalGate-96.png',
            'nanowires': 'nanowires-96.png',
            'oxygen': 'oxygen-96.png',
            'rocket_control_units': 'rocketControlUnit-48.png',
            'satellite': 'satelite-48.png',
            'silicon_dioxide': 'siliconDioxide-96.png',
            'silicon_germanium': 'siliconGermanium-96.png'
        }

    def generate_image_mapping(self):
        # NOTE: Generates the image mapping based on the recipes in recipes.py and normalizes recipe names to match image filenames.
        production_chain = Production_Chain().production_chain
        for recipe in production_chain.keys():
            words = recipe.split('_')
            normalized_name = words[0] + ''.join([word.capitalize() for word in words[1:]])
            image_file = f"{normalized_name}-48.png"
            self.image_mapping[recipe.lower()] = image_file

    def get_image(self, image_name):
        # INFO: Retrieves the specified image using the mapped name or handles special case mappings.
        if not self.game_directory:
            print("Game directory not set.")
            return None

        # Check if the image is a special case
        if image_name in self.special_case_mapping:
            image_file = self.special_case_mapping[image_name]
        else:
            words = image_name.split('_')
            normalized_name = words[0] + ''.join([word.capitalize() for word in words[1:]])
            image_file = self.image_mapping.get(image_name.lower())

        if image_file:
            image_path = os.path.join(self.game_directory, image_file)
            if os.path.exists(image_path):
                return QIcon(QPixmap(image_path))
            else:
                print(f"Image not found: {image_path}")
        else:
            print(f"No image mapping for resource: {image_name}")
        return None

    def ensure_images(self, required_images):
        # WARNING: Ensure all required images are available in the assets directory.
        for image_name in required_images:
            if not self.get_image(image_name):
                print(f"Missing image: {image_name}. Please ensure it is available in the assets folder or provide a fallback image.")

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
            pixmap = icon.pixmap(48, 48) if isinstance(icon, QIcon) else None

            if pixmap and not pixmap.isNull():
                # INFO: Adding image label to the layout.
                image_label = QLabel(self)
                image_label.setPixmap(pixmap)
                layout.addWidget(image_label, row * 2, col)

                # Text label (below the image)
                text_label = QLabel(image_name, self)
                text_label.setAlignment(Qt.Qt.AlignmentFlag.AlignLeft)
                layout.addWidget(text_label, row * 2 + 1, col)

    def load_styles(self):
        # INFO: Loads the CSS file and sets it as the stylesheet.
        css_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'gui', 'style.css'))
        if os.path.exists(css_path):
            with open(css_path, 'r') as file:
                self.setStyleSheet(file.read())
        else:
            print(f"CSS file not found at {css_path}")

if __name__ == "__main__":
    app = QApplication(sys.argv)

    # INFO: Create an instance of ImageLibrary and set the directory
    image_library = ImageLibrary()
    assets_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data', 'assets'))
    image_library.set_game_directory(assets_path)

    # Create and show the window
    window = ImageWindow(image_library)
    window.show()

    sys.exit(app.exec_())
