from typing import Optional, Dict, List, Any

from Core.errors import PROJECT, load_json, lookup, require_number

_UPGRADES_DATA: Dict[str, Any] = load_json(PROJECT / "Core" / "Resources" / "Upgrades.json")

_TECH_SETTINGS = _UPGRADES_DATA["TechManagerSettings"]
_MAPPINGS = _TECH_SETTINGS["Mappings"]
_LIMITS = _TECH_SETTINGS["Limits"]
_MULTIPLIERS = _TECH_SETTINGS["Multipliers"]

_TIERS_EDGE: Dict[str, int] = {k.lower(): v for k, v in _MAPPINGS["EdgeThroughput"]["Tiers"].items()}
_TIERS_ENERGY: Dict[str, int] = {k.lower(): v for k, v in _MAPPINGS["EnergyEfficiency"]["Tiers"].items()}
_TIERS_NODE: Dict[str, int] = {k.lower(): v for k, v in _MAPPINGS["NodeOutput"]["Tiers"].items()}
_TIERS_EXTRACT: Dict[str, float] = {k.lower(): v for k, v in _MAPPINGS["ExtractionTier"]["Tiers"].items()}

_EDGE_LIMIT_THROUGHPUT_TO_VALUE: Dict[int, int] = {
    row["throughput"]: row["limitValue"] for row in _LIMITS["EdgeThroughputLimits"]
}
_EDGE_LIMIT_VALUE_TO_INDEX: Dict[int, int] = {
    row["limitValue"]: idx for idx, row in enumerate(_LIMITS["EdgeThroughputLimits"])
}

_ND_LIMITS_BY_TECH: Dict[int, List[int]] = {
    row["techTier"]: row["throughput"] for row in _LIMITS["NDLimits"]
}

_NODE_OUTPUT_MULT_BY_TIER: Dict[int, int] = {
    row["techTier"]: row["value"] for row in _MULTIPLIERS["NodeOutput"]
}

_ENERGY_MULT_BY_TIER: Dict[int, float] = {
    row["techTier"]: row["value"] for row in _MULTIPLIERS["EnergyEfficiency"]
}


# CALC_MATH: The share of power buildings still use at an energy efficiency tier.
def energy_share(tier: Any) -> float:
    if tier not in _ENERGY_MULT_BY_TIER and isinstance(tier, int) and tier > max(_ENERGY_MULT_BY_TIER):
        return round(0.96 ** tier, 2)
    return lookup(_ENERGY_MULT_BY_TIER, tier, "energy efficiency tier")


# INFO: Turns your upgrade tiers into link limits and power savings.
class TechManager:
    def __init__(
        self,
        connection_Tech: Optional[str] = None,
        edge_throughput: Optional[float] = None,
        energy_efficiency: Optional[float] = None,
        tech_tier: Optional[int] = None,
        extraction_tier: Optional[float] = None
    ):
        self.connection_Tech = self.get_Connection_Tech_Stat(connection_Tech)
        self.edge_throughput = self.get_edge_throughput_limit(edge_throughput)
        self.energy_efficiency = energy_efficiency
        self.node_output_tech = self.get_node_output_multiplier(tech_tier)
        self.extraction_tier = extraction_tier

        if self.edge_throughput is not None and self.node_output_tech is not None:
            self.nd_limit = self.ND_Lim()
        else:
            self.nd_limit = None

    @property
    def energy_multiplier(self) -> float:
        return energy_share(self.energy_efficiency or 0)

    def ND_Lim(self) -> Optional[int]:
        if self.node_output_tech is None or self.edge_throughput is None:
            return None

        edge_idx = lookup(_EDGE_LIMIT_VALUE_TO_INDEX, self.edge_throughput, "edge throughput")
        row = lookup(_ND_LIMITS_BY_TECH, self.node_output_tech, "node output multiplier")
        return row[edge_idx]

    def get_edge_throughput_limit(self, throughput: Optional[Any]) -> Optional[int]:
        if throughput is None:
            return None
        if isinstance(throughput, str):
            throughput = _tier_value(_TIERS_EDGE, throughput, "edge throughput tier")
        if throughput in _EDGE_LIMIT_VALUE_TO_INDEX:
            return throughput
        return lookup(_EDGE_LIMIT_THROUGHPUT_TO_VALUE, throughput, "edge throughput tier")

    def get_node_output_multiplier(self, tech_tier: Optional[int]) -> Optional[int]:
        if tech_tier is None:
            return None
        if tech_tier not in _NODE_OUTPUT_MULT_BY_TIER and tech_tier in _ND_LIMITS_BY_TECH:
            return tech_tier
        return lookup(_NODE_OUTPUT_MULT_BY_TIER, tech_tier, "node output tier")

    def get_Connection_Tech_Stat(self, connection_Tech):
        if connection_Tech is None:
            return None
        return int(require_number("Connection tech", connection_Tech, minimum=0))


def _tier_value(table: Dict[str, Any], tier_text: Optional[str], what: str) -> Any:
    if tier_text is None:
        return None
    return lookup(table, str(tier_text).strip().lower(), what)


# INFO: The same, for tiers written as text like "Tier 3".
class TechUpgrades(TechManager):
    def __init__(self, connection_Tech=None, edge_throughput=None, energy_efficiency=None, tech_tier=None, extraction_tier=None):
        edge_throughput = self.map_edge_throughput_tier(edge_throughput) if isinstance(edge_throughput, str) else edge_throughput
        energy_efficiency = self.map_energy_efficiency_tier(energy_efficiency) if isinstance(energy_efficiency, str) else energy_efficiency
        tech_tier = self.map_node_output_tier(tech_tier) if isinstance(tech_tier, str) else tech_tier
        extraction_tier = self.map_extraction_tier(extraction_tier) if isinstance(extraction_tier, str) else extraction_tier
        super().__init__(connection_Tech, edge_throughput, energy_efficiency, tech_tier, extraction_tier)

    def map_extraction_tier(self, tier_text):
        return _tier_value(_TIERS_EXTRACT, tier_text, "extraction tier")

    def map_node_output_tier(self, tier_text):
        return _tier_value(_TIERS_NODE, tier_text, "node output tier")

    def map_edge_throughput_tier(self, tier_text):
        return _tier_value(_TIERS_EDGE, tier_text, "edge throughput tier")

    def map_energy_efficiency_tier(self, tier_text):
        return _tier_value(_TIERS_ENERGY, tier_text, "energy efficiency tier")

    def set_tech_levels_from_gui(self, inputs: dict) -> None:
        self.node_output_tech = self.get_node_output_multiplier(self.map_node_output_tier(inputs.get('node_output_tech', 'Tier 1')))
        self.edge_throughput = self.get_edge_throughput_limit(self.map_edge_throughput_tier(inputs.get('edge_throughput', 'Tier 1')))
        self.energy_efficiency = self.map_energy_efficiency_tier(inputs.get('energy_efficiency', 'Tier 1'))
        self.extraction_tier = self.map_extraction_tier(inputs.get('extraction_tech', 'Tier 1'))
        self.nd_limit = self.ND_Lim()
