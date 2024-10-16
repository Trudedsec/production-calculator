import sys
import traceback
import os
from PyQt5.QtWidgets import QApplication, QMessageBox
from root.gui.main_window import MainWindow

def main():
    try:
        app = QApplication([])

        # Initialize and prepare the main window
        window = MainWindow()
        window.setup_ui()
        window.show()

        # Execute the PyQt application loop
        sys.exit(app.exec_())

    except Exception as e:
        # Capture the exception details
        exc_type, exc_value, exc_tb = sys.exc_info()
        last_traceback = traceback.extract_tb(exc_tb)[-1]
        file_path = last_traceback.filename
        line_number = last_traceback.lineno
        error_message = last_traceback.line
        
        # Get a formatted string of the traceback details
        tb_details = ''.join(traceback.format_exception(exc_type, exc_value, exc_tb))
        
        # Create a visual file path structure
        formatted_path = format_file_structure(file_path, line_number)

        # Display a more descriptive error message
        QMessageBox.critical(None, "Application Error", 
                             f"An unexpected error occurred:\n\n{str(e)}\n\n"
                             f"File: {file_path}\nLine: {line_number}\nCode: {error_message}\n\n"
                             f"{formatted_path}\n\nDetails:\n{tb_details}")

def format_file_structure(error_file_path, error_line_number):
    """
    Generate a visual representation of the project structure and highlight the file and line.
    """
    # Extract just the file name to be highlighted
    error_file_name = os.path.basename(error_file_path)
    highlighted_structure = []
    
    # Example project structure, replace with actual structure if different
    structure = [
        "/root",
       
        "    |--Calculators",
        "         └──production_calculator.py",
        "         └──resource_calculator.py",
       
        "    |--data",
        "         └──calculations.py",
        "         └──imglib.py",
        "         └──production.py",
        "         └──recipes.py",
        "         └──upgrades.py",
        
        "    |--gui",
        "         └──live_update_window",
        "         └──main_window.py",
        "         └──table_view.py",
        "         └──visualization.py",
       
        "    |--resources",
        "         └──beacons.py",
        "         └──extractors.py",
        "         └──nodes.py",
        "         └──producers.py",

        "    |-- zebug",
        "         └── test.py",  
        "/--main.py"
    ]

    # Iterate through the structure and highlight the file where the error occurred
    for line in structure:
        if error_file_name in line:
            # Highlight the specific file and append the line information
            highlighted_line = f"{line}  <-- Error at line {error_line_number}"
            highlighted_structure.append(highlighted_line)
        else:
            highlighted_structure.append(line)

    return '\n'.join(highlighted_structure)

if __name__ == "__main__":
    main()
