import json
from dataclasses import dataclass
from typing import Optional

# Load the JSON file content
with open("root/data/Upgrades.json", "r") as file:
    upgrades_data = json.load(file)

# Extract relevant parts from the JSON
tech_mappings = upgrades_data["TechManagerSettings"]["Mappings"]
limits = upgrades_data["TechManagerSettings"]["Limits"]
multipliers = upgrades_data["TechManagerSettings"]["Multipliers"]

@dataclass
class UpgradeSettings:
    edge_throughput: float = None
    energy_efficiency: float = None
    tech_tier: int = None
    extraction_tier: float = None
    nd_limit: int = None

class TechManager:
    def __init__(
        self,
        edge_throughput: Optional[float] = None,
        energy_efficiency: Optional[float] = None,
        tech_tier: Optional[int] = None,
        extraction_tier: Optional[float] = None
    ):
        self.edge_throughput = self.get_edge_throughput_limit(edge_throughput)
        self.energy_efficiency = energy_efficiency
        self.node_output_tech = self.get_node_output_multiplier(tech_tier)
        self.extraction_tier = extraction_tier

        if self.edge_throughput is not None and self.node_output_tech is not None:
            self.nd_limit = self.ND_Lim()
        else:
            self.nd_limit = None

    def set_tech_settings(self, edge_throughput: float, energy_efficiency: float, tech_tier: int, extraction_tier: float):
        self.edge_throughput = self.get_edge_throughput_limit(edge_throughput)
        self.energy_efficiency = energy_efficiency
        self.node_output_tech = self.get_node_output_multiplier(tech_tier)
        self.extraction_tier = extraction_tier

        self.nd_limit = self.ND_Lim()

        self.settings = UpgradeSettings(
            edge_throughput=self.edge_throughput,
            energy_efficiency=self.energy_efficiency,
            tech_tier=self.node_output_tech,
            extraction_tier=self.extraction_tier,
            nd_limit=self.ND_Lim()
        )

    def get_tech_data(self) -> UpgradeSettings:
        return UpgradeSettings(
            edge_throughput=self.edge_throughput,
            energy_efficiency=self.energy_efficiency,
            tech_tier=self.node_output_tech,
            extraction_tier=self.extraction_tier,
            nd_limit=self.ND_Lim()
        )

    def ND_Lim(self):
        ND_Limits = {limit['techTier']: limit['throughput'] for limit in limits['NDLimits']}
        edge_throughput_mapping = {limit['limitValue']: index for index, limit in enumerate(limits['EdgeThroughputLimits'])}
        # Convert edge throughput to a valid row index
        throughput_key = edge_throughput_mapping.get(self.edge_throughput)
        if throughput_key is None and int(self.edge_throughput) in edge_throughput_mapping.values():
            throughput_key = int(self.edge_throughput)  # Fallback if self.edge_throughput is an index
        tech_key = self.node_output_tech  # Node output tech serves as the column search key
        if throughput_key is not None and tech_key in ND_Limits:
            result = ND_Limits[tech_key][throughput_key]
            return result
        return None


    def get_edge_throughput_limit(self, throughput):
        # Extract edge throughput limits from the JSON data
        edge_limits = {limit['throughput']: limit['limitValue'] for limit in limits['EdgeThroughputLimits']}
        return edge_limits.get(throughput, throughput)

    def get_node_output_multiplier(self, tech_tier):
        # Extract node output multiplier from the JSON data
        node_output_multipliers = {multiplier['techTier']: multiplier['value'] for multiplier in multipliers['NodeOutput']}
        return node_output_multipliers.get(tech_tier, tech_tier)

class TechUpgrades(TechManager):
    def __init__(
        self,
        edge_throughput: Optional[float] = None,
        energy_efficiency: Optional[float] = None,
        tech_tier: Optional[int] = None,
        extraction_tier: Optional[float] = None
    ):
        # Properly initialize the parent class (TechManager)
        super().__init__(
            edge_throughput=edge_throughput,
            energy_efficiency=energy_efficiency,
            tech_tier=tech_tier,
            extraction_tier=extraction_tier
        )

    def map_extraction_tier(self, tier_text):
        tiers = {key: value for key, value in tech_mappings["ExtractionTier"]["Tiers"].items()}
        return tiers.get(tier_text, 0)

    def map_node_output_tier(self, tier_text):
        tiers = {key: value for key, value in tech_mappings["NodeOutput"]["Tiers"].items()}
        return tiers.get(tier_text, 0)

    def map_edge_throughput_tier(self, tier_text):
        tiers = {key: value for key, value in tech_mappings["EdgeThroughput"]["Tiers"].items()}
        return tiers.get(tier_text, 0)

    def map_energy_efficiency_tier(self, tier_text):
        tiers = {key: value for key, value in tech_mappings["EnergyEfficiency"]["Tiers"].items()}
        return tiers.get(tier_text, 0)

    def set_tech_levels_from_gui(self, inputs: dict) -> None:
        self.node_output_tech = self.map_node_output_tier(inputs.get('node_output_tech', 'Tier 1'))
        self.edge_throughput = self.map_edge_throughput_tier(inputs.get('edge_throughput', 'Tier 1'))
        self.energy_efficiency = self.map_energy_efficiency_tier(inputs.get('energy_efficiency', 'Tier 1'))
        self.extraction_tier = self.map_extraction_tier(inputs.get('extraction_tech', 'Tier 1'))

        super().set_tech_settings(
            edge_throughput=self.edge_throughput,
            energy_efficiency=self.energy_efficiency,
            tech_tier=self.node_output_tech,
            extraction_tier=self.extraction_tier
        )
