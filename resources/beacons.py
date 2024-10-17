class Beacons:
    def __init__(self):
        self.beacon_tier = None
        self.extractor_beacon_type = None
        self.producer_beacon_type = None
        self.extractor_beacon_quantity = 0
        self.producer_beacon_quantity = 0
        self.efficiency_bonus = 0
        self.consumption_penalty = 0
        self.energy_cost = 0

    def set_beacon_settings(self, beacon_tier, extractor_type, producer_type, extractor_qty, producer_qty):
        """Set beacon settings directly from passed parameters."""
        self.beacon_tier = beacon_tier
        self.extractor_beacon_type = extractor_type
        self.producer_beacon_type = producer_type
        self.extractor_beacon_quantity = extractor_qty
        self.producer_beacon_quantity = producer_qty

        # Update internal beacon settings
        self.update_efficiency_bonus(self.beacon_tier)
        self.calculate_energy_cost(self.beacon_tier)
        self.update_consumption_penalty()

    def update_efficiency_bonus(self, tier):
        """Updates efficiency bonus based on the beacon type and tier."""
        if self.extractor_beacon_type == 'Speed':
            if tier == 'Tier 1':
                self.efficiency_bonus = 0.04
            elif tier == 'Tier 2':
                self.efficiency_bonus = 0.08
            elif tier == 'Tier 3':
                self.efficiency_bonus = 0.12
        elif self.extractor_beacon_type == 'Producer':
            if tier == 'Tier 1':
                self.efficiency_bonus = 0.02
            elif tier == 'Tier 2':
                self.efficiency_bonus = 0.04
            elif tier == 'Tier 3':
                self.efficiency_bonus = 0.06

    def calculate_energy_cost(self, tier):
        """Calculates the energy cost based on the beacon tier."""
        tier_mapping = {'Tier 1': 1, 'Tier 2': 2, 'Tier 3': 3}
        self.energy_cost = 8.28 * tier_mapping.get(tier, 1)

    def update_consumption_penalty(self):
        """Updates the consumption penalty based on the beacon type."""
        if 'Speed' in self.extractor_beacon_type:
            self.consumption_penalty = self.efficiency_bonus
        else:
            self.consumption_penalty = 0

    def get_efficiency_bonus(self):
        """Returns the efficiency bonus."""
        return self.efficiency_bonus

    def get_energy_cost(self):
        """Returns the energy cost."""
        return self.energy_cost

    def get_extractor_beacon_quantity(self):
        """Returns the number of extractor beacons."""
        return self.extractor_beacon_quantity
