import sys
from root.resources.extractors import Extractors
from root.resources.beacons import Beacons
from root.data.recipes import Production_Chain
from root.data.upgrades import TechUpgrades
from root.gui.main_window import MainWindow
from root.gui.live_update_window import LiveUpdateWindow



def run_integration():
    print("\n==== Integration Tests ====")

    # Initialize the PyQt5 application
    app = QApplication(sys.argv)

    # 1. Create the Main Application Window
    try:
        main_gui = MainWindow()
        main_gui.show()
    except Exception as err:
        print(f"Error initializing Main GUI: {err}")
        return

    # 2. Create the Live Update Window
    try:
        live_update_gui = LiveUpdateWindow()
        live_update_gui.show()
    except Exception as err:
        print(f"Error initializing Live Update Window: {err}")
        return

    # 3. Establish real-time link between the main and live update windows
    link_windows_for_live_updates(main_gui, live_update_gui)

    # Run the PyQt application loop
    sys.exit(app.exec_())

def link_windows_for_live_updates(main_gui, live_update_gui):
    """
    Link signals from the main GUI to update the live update window with user actions.
    """
    settings_map = {
        main_gui.product_dropdown: "Product selected",
        main_gui.target_input: "Target Amount",
        main_gui.min_yield_input: "Min Yield",
        main_gui.beacon_tier_dropdown: "Beacon Tier",
        main_gui.extractor_beacon_type_dropdown: "Extractor Beacon Type",
        main_gui.producer_beacon_type_dropdown: "Producer Beacon Type",
        main_gui.extraction_tech_dropdown: "Extraction Tech Tier",
        main_gui.node_output_tech_dropdown: "Node Output Tech Tier",
        main_gui.edge_throughput_dropdown: "Edge Throughput",
        main_gui.energy_efficiency_dropdown: "Energy Efficiency",
        main_gui.extractor_beacon_slider: "Extractor Beacon Quantity",
        main_gui.producer_beacon_slider: "Producer Beacon Quantity"
    }

    for widget, description in settings_map.items():
        if hasattr(widget, "currentIndexChanged"):  # Handle dropdowns
            widget.currentIndexChanged.connect(
                lambda _, w=widget, d=description: update_live_display(live_update_gui, f"{d}: {w.currentText()}")
            )
        elif hasattr(widget, "textChanged"):  # Handle text inputs
            widget.textChanged.connect(
                lambda _, w=widget, d=description: update_live_display(live_update_gui, f"{d}: {w.text()}")
            )
        elif hasattr(widget, "valueChanged"):  # Handle sliders
            widget.valueChanged.connect(
                lambda _, w=widget, d=description: update_live_display(live_update_gui, f"{d}: {w.value()}")
            )

def update_live_display(live_update_window, message):
    """Send real-time updates to the Live Update Window"""
    try:

        key, value = message.split(": ")
        live_update_window.update_variable(key.strip(), value.strip())
    except ValueError:
  
        print(f"Invalid update message format: {message}")


if __name__ == "__main__":
    run_integration()
