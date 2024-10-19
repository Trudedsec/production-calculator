import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from PyQt5.QtWidgets import QApplication, QLabel, QMainWindow, QVBoxLayout, QWidget
from PyQt5.QtGui import QPixmap, QIcon
from root.data.recipes import Production_Chain


class ImageLibrary:
    def __init__(self):
        self.game_directory = None
        self.image_mapping = {}
        self.generate_image_mapping()

    def set_game_directory(self, base_directory):
        """
        Sets the game directory to the specified assets directory.
        """
        self.game_directory = base_directory
        if not os.path.exists(self.game_directory):
            print(f"Assets directory does not exist: {self.game_directory}")
            self.game_directory = None

    def generate_image_mapping(self):
        """
        Generates the image mapping based on the recipes in recipes.py.
        Normalizes recipe names to match the image filenames.
        """
        production_chain = Production_Chain().production_chain
        for recipe in production_chain.keys():
            # Normalize the recipe name: remove underscores and capitalize words
            normalized_name = ''.join([word.capitalize() for word in recipe.split('_')])
            image_file = f"{normalized_name}-48.png"
            self.image_mapping[recipe.lower()] = image_file

    def get_image(self, image_name):
        """
        Retrieves the specified image using the mapped name.
        If the image is not found, prints a warning message.
        """
        if not self.game_directory:
            print("Game directory not set.")
            return None

        # Normalize image name to match the mapped format
        normalized_name = ''.join([word.capitalize() for word in image_name.split('_')])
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
        """
        Checks if all required images are available in the assets directory.
        Downloads them if they are missing.
        """
        for image_name in required_images:
            if not self.get_image(image_name):
                print(f"Missing image: {image_name}. Please ensure it is available in the assets folder or provide a fallback image.")

class ImageWindow(QMainWindow):
    def __init__(self, image_library):
        super().__init__()
        self.setWindowTitle("Image Display Window")
        self.setGeometry(100, 100, 800, 600)

        # Create a central widget and layout
        central_widget = QWidget(self)
        layout = QVBoxLayout(central_widget)

        # Set the central widget
        self.setCentralWidget(central_widget)

        # Add images to the layout
        for image_name in image_library.image_mapping.keys():
            pixmap = image_library.get_image(image_name)
            if pixmap:
                label = QLabel(self)
                label.setPixmap(pixmap.pixmap(48, 48))
                layout.addWidget(label)

if __name__ == "__main__":
    app = QApplication(sys.argv)

    # Create an instance of ImageLibrary and set the directory
    image_library = ImageLibrary()
    image_library.set_game_directory(os.path.abspath(os.path.join(os.path.dirname(__file__), 'assets')))

    # Create and show the window
    window = ImageWindow(image_library)
    window.show()

    sys.exit(app.exec_())
