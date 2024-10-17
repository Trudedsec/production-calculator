class TechUpgrades:
    def __init__(self):
        self.extraction_tech_level = 0
        self.node_output_tech_level = 0
        self.edge_throughput_tech_level = 0
        self.energy_efficiency_tier = 0

    def set_tech_levels_from_gui(self, inputs):
        """
        Set tech levels directly from passed inputs, typically coming from a GUI.
        Args:
            inputs (dict): A dictionary containing tech level inputs.
        """
        self.extraction_tech_level = self.map_extraction_tier(inputs.get('extraction_tech', 'Tier 1')) 
        self.node_output_tech_level = self.map_node_output_tier(inputs.get('node_output_tech', 'Tier 1'))
        self.edge_throughput_tech_level = self.map_edge_throughput_tier(inputs.get('edge_throughput', 'Tier 1'))
        self.energy_efficiency_tier = self.map_energy_efficiency_tier(inputs.get('energy_efficiency', 'Tier 1'))
        
        print("[DEBUG] Tech levels set from GUI inputs.")

    def get_tech_data(self):
        """
        Returns the current tech upgrade settings for use by other modules.
        """
        return {
            'extraction_bonus': self.get_extraction_bonus(),
            'node_output_multiplier': self.get_node_output_multiplier(),
            'edge_throughput_limit': self.get_edge_throughput_limit(),
            'energy_efficiency_reduction': self.get_energy_efficiency_reduction()
        }

    def send_to_extractors(self, extractors_instance):
        """
        Sends the tech-related settings to an Extractors instance.
        
        Args:
            extractors_instance (Extractors): An instance of the Extractors class to update.
        """
        settings = self.get_tech_data()
        extractors_instance.set_tech_settings_from_data(settings)

    # Helper functions to map dropdown selections to tech levels
    def map_extraction_tier(self, tier_text):
        tiers = {
            'Tier 1': 1,
            'Tier 2': 2,
            'Tier 3': 3,
            'Tier 4': 4,
            'Tier 5': 5,
            'Tier 6': 6
        }
        return tiers.get(tier_text, 0)

    def map_node_output_tier(self, tier_text):
        tiers = {
            'Tier 1': 1,
            'Tier 2': 2,
            'Tier 3': 3,
            'Tier 4': 4,
            'Tier 5': 5
        }
        return tiers.get(tier_text, 0)

    def map_edge_throughput_tier(self, tier_text):
        tiers = {
            'Tier 1': 1,
            'Tier 2': 2,
            'Tier 3': 3
        }
        return tiers.get(tier_text, 0)

    def map_energy_efficiency_tier(self, tier_text):
        tiers = {
            'Tier 1': 1,
            'Tier 2': 2,
            'Tier 3': 3,
            'Tier 4': 4,
            'Tier 5': 5,
            'Tier 6': 6,
            'Tier 7': 7,
            'Tier 8': 8,
            'Tier 9': 9,
            'Tier 10': 10
        }
        return tiers.get(tier_text, 0)

    def get_extraction_bonus(self):
        extraction_bonuses = {1: 1.3, 2: 1.6, 3: 2.0, 4: 2.5, 5: 3.0, 6: 3.5}
        return extraction_bonuses.get(self.extraction_tech_level, 1.0)

    def get_node_output_multiplier(self):
        node_output_multipliers = {1: 4, 2: 8, 3: 12, 4: 24, 5: 32}
        return node_output_multipliers.get(self.node_output_tech_level, 1)

    def get_edge_throughput_limit(self):
        edge_throughput_limits = {1: 16, 2: 24, 3: 32}
        return edge_throughput_limits.get(self.edge_throughput_tech_level, 10)

    def get_energy_efficiency_reduction(self):
        base_reduction = 4
        calculate_reduction = lambda tier: base_reduction * tier
        return calculate_reduction(self.energy_efficiency_tier)
