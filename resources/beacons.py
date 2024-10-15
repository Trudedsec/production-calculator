from root.gui.gui_main_window import MainWindow
class Beacons:

    def __init__(self, beacon_type='Speed', beacon_tier='I'):
        self.beacon_count = 0
        self.beacon_type = beacon_type
        self.beacon_tier = beacon_tier
        self.efficiency_bonus = 0.0
        self.energy_cost = 0.0
        self.consumption_penalty = 0.0

    def set_beacon_settings_from_gui(self, gui):
        """Sets the beacon settings based on the user inputs from the GUI dropdowns."""
        self.beacon_type = gui.extractor_beacon_type_dropdown.currentText()  # Example for extractors
        self.beacon_tier = gui.beacon_tier_dropdown.currentText()

        self.update_efficiency_bonus(self.beacon_tier)
        self.calculate_energy_cost(self.beacon_tier)
        self.update_consumption_penalty()

    def send_beacon_data(self, extractor, producer):
        """Sends the beacon data to extractor and producer modules."""
        extractor.set_beacon_settings(self.beacon_type, self.beacon_tier, self.efficiency_bonus, self.consumption_penalty, self.energy_cost)
        producer.set_beacon_settings(self.beacon_type, self.beacon_tier, self.efficiency_bonus, self.consumption_penalty, self.energy_cost)

    def set_beacons(self, count, beacon_type, tier='I'):
        self.beacon_count = count
        self.beacon_type = beacon_type
        self.beacon_tier = tier
        self.update_efficiency_bonus(tier)
        self.calculate_energy_cost(tier)
        self.update_consumption_penalty()

    def update_efficiency_bonus(self, tier):
        # Apply bonuses based on beacon type and tier
        if self.beacon_type == 'Speed':
            if tier == 'Tier 1':
                self.efficiency_bonus = 0.04  # Speed Tier I bonus
            elif tier == 'Tier 2':
                self.efficiency_bonus = 0.08  # Speed Tier II bonus
            elif tier == 'Tier 3':
                self.efficiency_bonus = 0.12  # Speed Tier III bonus
        elif self.beacon_type == 'Producer':
            if tier == 'Tier 1':
                self.efficiency_bonus = 0.02  # Producer Tier I bonus
            elif tier == 'Tier 2':
                self.efficiency_bonus = 0.04  # Producer Tier II bonus
            elif tier == 'Tier 3':
                self.efficiency_bonus = 0.06  # Producer Tier III bonus

    def calculate_energy_cost(self, tier):
        # Energy cost is mapped based on the tier of the beacon
        tier_mapping = {'Tier 1': 1, 'Tier 2': 2, 'Tier 3': 3}
        self.energy_cost = 8.28 * tier_mapping.get(tier, 1)  # Default to Tier I if not recognized

    def update_consumption_penalty(self):
        # Only apply a consumption penalty for Speed beacons
        if 'Speed' in self.beacon_type:
            self.consumption_penalty = self.efficiency_bonus
        else:
            self.consumption_penalty = 0

    def get_total_bonus(self):
        # Return the total production bonus based on the number of beacons
        return 1 + self.beacon_count * self.efficiency_bonus

    def get_total_consumption_penalty(self):
        # Return the total consumption penalty based on the number of beacons
        return 1 + self.beacon_count * self.consumption_penalty

    def get_energy_cost(self):
        return self.energy_cost
    
    def send_beacon_data(self, extractor, producer):
        """Sends the beacon data to extractor and producer modules."""
        extractor.set_beacon_settings(self.beacon_type, self.beacon_tier, self.efficiency_bonus, self.consumption_penalty, self.energy_cost)
        producer.set_beacon_settings(self.beacon_type, self.beacon_tier, self.efficiency_bonus, self.consumption_penalty, self.energy_cost)
