class ExtractorDebugWindow(MainWindow):
    """
    Custom window for debugging extractors. Extends the existing MainWindow.
    Allows dynamic inputs for extractor calculations.
    """
    def __init__(self, live_update_gui):
        super().__init__()
        self.live_update_gui = live_update_gui  # Reference to LiveUpdateWindow
        self.setup_ui()

    def setup_ui(self):
        super().setup_ui()
        self.setWindowTitle("Extractor Debug Tool")

        # Connect Calculate Button to Run Extractor Calculations
        self.calculate_button.setText("Run Extractor Calculation")
        self.calculate_button.clicked.connect(self.run_extractor_debug)

    def run_extractor_debug(self):
        """
        Use current GUI inputs to dynamically run extractor calculations and display results.
        """
        try:
            # Step 1: Collect inputs from the GUI
            self.collect_inputs()
            inputs = self.user_inputs

            # Initialize the Extractors class with values from the GUI
            try:
                product = inputs['product'].split(": ", 1)[1]
                target_amount = int(inputs['target_amount'])
                min_yield = float(inputs['min_yield'])

                # Step 2: Initialize Extractors
                extractors = Extractors(
                    product=product,
                    target_amount=target_amount,
                    min_yield=min_yield
                )
            except KeyError as ke:
                raise ValueError(f"Missing input: {str(ke)}")
            except ValueError as ve:
                raise ValueError("Invalid product or data format. Please check your inputs.")

            # **Ensure Beacons and Tech Upgrades** are properly configured
            beacons = Beacons()
            tech_upgrades = TechUpgrades()

            # Apply beacon settings from GUI inputs
            beacons.set_beacon_settings(
                beacon_tier=inputs.get('beacon_tier'),
                extractor_type=inputs.get('extractor_beacon_type'),
                producer_type=None,
                extractor_qty=inputs.get('extractor_beacon_quantity'),
                producer_qty=0
            )
            # Send beacon configuration to Extractors
            beacons.send_beacon_data_to_modules(extractors, None)

            # **Apply tech upgrades based on GUI selections**
            tech_upgrades.set_tech_levels_from_gui(self)  # Ensure `self` has the correct dropdown names
            extractors.set_tech_settings(
            extraction_tech_level=tech_upgrades.extraction_tech_level,  # Get the correct tech levels
            extraction_bonus=tech_upgrades.get_extraction_bonus(),
            node_output_multiplier=tech_upgrades.get_node_output_multiplier(),
            edge_throughput_limit=tech_upgrades.get_edge_throughput_limit()
            )

            # Debug Tracking & Execution
            log_data = {
                "Inputs": {
                    "Product": product,
                    "Target Amount": target_amount,
                    "Min Yield": min_yield,
                    "Beacon Tier": inputs.get('beacon_tier'),
                    "Extractor Beacon Type": inputs.get('extractor_beacon_type')
                },
                "Steps": []
            }

            # **Run Calculations**
            try:
                max_output = extractors.calculate_max_output(5)
                extractors_needed, data_tracker = extractors.calculate_total_extractors_needed()

                # Log details
                log_data["Steps"].append(f"Max Output Calculated: {max_output}")
                log_data["Steps"].append(f"Extractors Needed: {extractors_needed}")
                for key, value in data_tracker.items():
                    log_data["Steps"].append(f"{key}: {value}")

            except Exception as calc_error:
                raise RuntimeError(f"Calculation failed: {str(calc_error)}")

            # Display Results in the Live Update Window
            self.live_update_gui.display_extractor_debug_data(log_data)

        except ValueError as input_error:
            QMessageBox.warning(self, "Input Error", f"Invalid input: {str(input_error)}")
            print(f"Input Error: {traceback.format_exc()}")
        except RuntimeError as runtime_error:
            QMessageBox.critical(self, "Calculation Error", f"An error occurred during calculations: {str(runtime_error)}")
            print(f"Calculation Error: {traceback.format_exc()}")
        except Exception as e:
            print(f"Unexpected Error: {traceback.format_exc()}")

            """
            Use current GUI inputs to dynamically run extractor calculations and display results.
            """
            try:
                # Step 1: Collect inputs from the GUI
                self.collect_inputs()
                inputs = self.user_inputs

                # Initialize the Extractors class with values from the GUI
                try:
                    product = inputs['product'].split(": ", 1)[1]
                    target_amount = int(inputs['target_amount'])
                    min_yield = float(inputs['min_yield'])

                    # Step 2: Initialize Extractors
                    extractors = Extractors(
                        product=product,
                        target_amount=target_amount,
                        min_yield=min_yield
                    )
                except KeyError as ke:
                    raise ValueError(f"Missing input: {str(ke)}")
                except ValueError as ve:
                    raise ValueError("Invalid product or data format. Please check your inputs.")

                # Configure Beacons and Tech Upgrades from GUI settings
                beacons = Beacons()
                tech_upgrades = TechUpgrades()

                # Apply beacon settings from GUI inputs
                beacons.set_beacon_settings(
                    beacon_tier=inputs.get('beacon_tier'),
                    extractor_type=inputs.get('extractor_beacon_type'),
                    producer_type=None,
                    extractor_qty=inputs.get('extractor_beacon_quantity'),
                    producer_qty=0
                )
                beacons.send_beacon_data_to_modules(extractors, None)

                # Apply tech upgrades from GUI selections
                tech_upgrades.set_tech_levels_from_gui(inputs)  # Adjusted: pass user inputs, not the MainWindow instance
                extractors.set_tech_settings(
                extraction_tech_level=tech_upgrades.extraction_tech_level,  # Get the correct tech levels
                extraction_bonus=tech_upgrades.get_extraction_bonus(),
                node_output_multiplier=tech_upgrades.get_node_output_multiplier(),
                edge_throughput_limit=tech_upgrades.get_edge_throughput_limit()
                )

                # Step 3: Log and track all steps
                log_data = {
                    "Inputs": {
                        "Product": product,
                        "Target Amount": target_amount,
                        "Min Yield": min_yield,
                        "Beacon Tier": inputs.get('beacon_tier'),
                        "Extractor Beacon Type": inputs.get('extractor_beacon_type')
                    },
                    "Steps": []
                }

                # Step 4: Execute extraction calculations and track
                try:
                    max_output = extractors.calculate_max_output(5)
                    extractors_needed, data_tracker = extractors.calculate_total_extractors_needed()

                    # Add to log data
                    log_data["Steps"].append(f"Max Output Calculated: {max_output}")
                    log_data["Steps"].append(f"Extractors Needed: {extractors_needed}")
                    for key, value in data_tracker.items():
                        log_data["Steps"].append(f"{key}: {value}")

                except Exception as calc_error:
                    raise RuntimeError(f"Calculation failed: {str(calc_error)}")

                # Step 5: Display data in the Live Update Window
                self.live_update_gui.display_extractor_debug_data(log_data)

            except ValueError as input_error:
                QMessageBox.warning(self, "Input Error", f"Invalid input: {str(input_error)}")
                print(f"Input Error: {traceback.format_exc()}")
            except RuntimeError as runtime_error:
                QMessageBox.critical(self, "Calculation Error", f"An error occurred during calculations: {str(runtime_error)}")
                print(f"Calculation Error: {traceback.format_exc()}")
            except Exception as e:
                print(f"Unexpected Error: {traceback.format_exc()}")
