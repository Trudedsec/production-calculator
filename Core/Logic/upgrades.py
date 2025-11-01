import json
from dataclasses import dataclass
from typing import Optional

# Load the JSON file content
with open("Core/Resources/Upgrades.json", "r") as file:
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
        ND_Limits = {row['techTier']: row['throughput'] for row in limits['NDLimits']}
        # Map limitValue → index (0..3)
        edge_idx_by_limit = {limit['limitValue']: idx for idx, limit in enumerate(limits['EdgeThroughputLimits'])}

        throughput_key = None
        if self.edge_throughput in edge_idx_by_limit:
            throughput_key = edge_idx_by_limit[self.edge_throughput]           # self.edge_throughput is a limitValue (e.g., 32)
        elif isinstance(self.edge_throughput, int) and 0 <= self.edge_throughput <= 3:
            throughput_key = self.edge_throughput                               # already an index (0..3)

        tech_key = self.node_output_tech  # e.g., 2,4,8,12,24,32

        if throughput_key is not None and tech_key in ND_Limits:
            return ND_Limits[tech_key][throughput_key]
        return None


    def get_edge_throughput_limit(self, throughput):
        if isinstance(throughput, str):
            tiers = {k.lower(): v for k, v in tech_mappings["EdgeThroughput"]["Tiers"].items()}
            mapped = tiers.get(throughput.lower())
            if mapped is not None:
                throughput = mapped
        edge_limits = {limit['throughput']: limit['limitValue'] for limit in limits['EdgeThroughputLimits']}
        return edge_limits.get(throughput, throughput)

    def get_node_output_multiplier(self, tech_tier):
        # Extract node output multiplier from the JSON data
        node_output_multipliers = {multiplier['techTier']: multiplier['value'] for multiplier in multipliers['NodeOutput']}
        return node_output_multipliers.get(tech_tier, tech_tier)

class TechUpgrades(TechManager):
    def __init__(self, edge_throughput=None, energy_efficiency=None, tech_tier=None, extraction_tier=None):
        # Normalize text → numbers using JSON mappings
        map_edge = lambda t: self.map_edge_throughput_tier(t) if isinstance(t, str) else t
        map_energy = lambda t: self.map_energy_efficiency_tier(t) if isinstance(t, str) else t
        map_node = lambda t: self.map_node_output_tier(t) if isinstance(t, str) else t
        map_extract = lambda t: self.map_extraction_tier(t) if isinstance(t, str) else t

        edge_throughput = map_edge(edge_throughput)
        energy_efficiency = map_energy(energy_efficiency)
        tech_tier = map_node(tech_tier)
        extraction_tier = map_extract(extraction_tier)

        super().__init__(edge_throughput, energy_efficiency, tech_tier, extraction_tier)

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
