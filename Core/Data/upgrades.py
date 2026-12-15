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


def _from_text(table: Dict[str, Any], value: Any, what: str) -> Any:
    if isinstance(value, str):
        return lookup(table, value.strip().lower(), what)
    return value


# INFO: Turns your upgrade tiers, as numbers or as text like "Tier 3", into link limits and power savings.
class TechUpgrades:
    def __init__(self, connection_Tech=None, edge_throughput=None, energy_efficiency=None, tech_tier=None, extraction_tier=None):
        self.connection_Tech = None if connection_Tech is None else int(require_number("Connection tech", connection_Tech, minimum=0))
        self.energy_efficiency = _from_text(_TIERS_ENERGY, energy_efficiency, "energy efficiency tier")
        self.extraction_tier = _from_text(_TIERS_EXTRACT, extraction_tier, "extraction tier")
        self.set_tiers(edge_throughput, tech_tier)

    def set_tiers(self, edge_throughput: Any, tech_tier: Any) -> None:
        edge = _from_text(_TIERS_EDGE, edge_throughput, "edge throughput tier")
        if edge is not None and edge not in _EDGE_LIMIT_VALUE_TO_INDEX:
            edge = lookup(_EDGE_LIMIT_THROUGHPUT_TO_VALUE, edge, "edge throughput tier")
        node = _from_text(_TIERS_NODE, tech_tier, "node output tier")
        if node is not None and not (node not in _NODE_OUTPUT_MULT_BY_TIER and node in _ND_LIMITS_BY_TECH):
            node = lookup(_NODE_OUTPUT_MULT_BY_TIER, node, "node output tier")
        self.edge_throughput, self.node_output_tech = edge, node
        self.nd_limit = self.ND_Lim()

    def set_tech_levels_from_gui(self, inputs: dict) -> None:
        self.energy_efficiency = _from_text(_TIERS_ENERGY, inputs.get('energy_efficiency', 'Tier 1'), "energy efficiency tier")
        self.extraction_tier = _from_text(_TIERS_EXTRACT, inputs.get('extraction_tech', 'Tier 1'), "extraction tier")
        self.set_tiers(inputs.get('edge_throughput', 'Tier 1'), inputs.get('node_output_tech', 'Tier 1'))

    @property
    def energy_multiplier(self) -> float:
        return energy_share(self.energy_efficiency or 0)

    def ND_Lim(self) -> Optional[int]:
        if self.node_output_tech is None or self.edge_throughput is None:
            return None
        edge_idx = lookup(_EDGE_LIMIT_VALUE_TO_INDEX, self.edge_throughput, "edge throughput")
        return lookup(_ND_LIMITS_BY_TECH, self.node_output_tech, "node output multiplier")[edge_idx]
