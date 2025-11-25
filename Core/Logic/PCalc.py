from dataclasses import dataclass
from typing import Dict, Any, Optional

from Core.Data import TechUpgrades, BeaconInfo

DEFAULT_INPUTS: Dict[str, Any] = {
    # Core production target
    "recipe_name": "gen4_chip",
    "target_rate": 700.0,  # units per tick
    "min_yield": 50.0,

    # Tech tiers
    "node_output_tech": "Tier 4",
    "edge_throughput": "Tier 3",
    "extraction_tech": "Tier 5",

    # Beacon configuration
    "beacon_tier": "Tier 3",
    "extractor_beacon_type": "Speed",
    "producer_beacon_type": "Production",
    "extractor_beacon_quantity": 0,
    "producer_beacon_quantity": 0,
}

def build_inputs(overrides: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Return a merged input dict (defaults + optional user overrides)"""

    cfg = DEFAULT_INPUTS.copy()
    if overrides:
        cfg.update(overrides)
    return cfg

@dataclass
class TechConfig:
    tech: TechUpgrades


@dataclass
class BeaconConfig:
    extractor: BeaconInfo
    producer: BeaconInfo

def translate_tech(inputs: Dict[str, Any]) -> TechConfig:
    tech = TechUpgrades()
    tech.set_tech_levels_from_gui(inputs)
    return TechConfig(tech=tech)
