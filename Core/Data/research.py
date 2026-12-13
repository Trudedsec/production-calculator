from dataclasses import dataclass
from typing import Dict, Tuple

from Core.Data.modes import EMPIRE, INFINITE

BOTH = (EMPIRE, INFINITE)


@dataclass(frozen=True)
class Research:
    """What a research lets you use. Names are the ones the game shows."""
    unlocks: Tuple[str, ...] = ()
    needs: Tuple[str, ...] = ()     # has to be done first
    modes: Tuple[str, ...] = BOTH
    infinite: Tuple[str, ...] = ()  # unlocked on top of that in Infinite

    def parts(self, mode: str) -> Tuple[str, ...]:
        if mode not in self.modes:
            return ()
        return self.unlocks + (self.infinite if mode == INFINITE else ())


def _ladder(name: str, tiers: int, part: str, modes: Tuple[str, ...], first_needs: Tuple[str, ...] = ()) -> Dict[str, Research]:
    """Research with tiers. Tier 3 unlocks part_3 and needs tier 2."""
    return {
        f"{name} {tier}": Research((f"{part}_{tier}",), (f"{name} {tier - 1}",) if tier > 1 else first_needs, modes)
        for tier in range(1, tiers + 1)
    }


# INFO: Items not found here need no research: bricks, iron plates, gears, every
# science up to yellow, and the coal power plant.
RESEARCH: Dict[str, Research] = {
    # Production
    'Steel Making': Research(('steel',)),
    'Copper Production Tech': Research(('copper_plates', 'copper_cables'), ('Steel Making',)),
    'Silicon Production Tech': Research(('silicon',), ('Copper Production Tech',)),
    'Oil Production Tech': Research(('petroleum_barrel', 'plastics', 'sulfur'), ('Silicon Production Tech',), infinite=('insulated_wire',)),
    'Aluminium Production Tech': Research(('aluminum',), ('Oil Production Tech',)),
    'Graphite Production Tech': Research(('graphene',), ('Aluminium Production Tech',)),
    'Hafnium Production Tech': Research(('hafnium_plate',), ('Graphite Production Tech',)),
    'Titanium Production Tech': Research(('titanium_plate',), ('Hafnium Production Tech',)),
    'Cobalt Production Tech': Research(('cobalt_plate',), ('Titanium Production Tech',)),
    'Coal Combustor Tech': Research(('coal_ash',), ('Advanced Electronics',)),

    # Electronics
    'Basic Electronics': Research(('gen1_chip',), ('Steel Making',)),
    'Improved Electronics': Research(('gen2_chip', 'oxygen', 'silicon_dioxide'), ('Basic Electronics',), infinite=('solar',)),
    'Advanced Electronics': Research(('gen3_chip', 'phenolic_resin', 'low_k_dielectric'), ('Improved Electronics',)),
    'Hi-Tech Electronics': Research(
        ('gen4_chip', 'high_k_dielectric', 'hg_copper_plates', 'hg_copper_cables', 'heat_sink', 'germanium', 'silicon_germanium'),
        ('Advanced Electronics',), infinite=('hg_copper_ore',)),
    'Nanoelectronics': Research(
        ('gen5_chip', 'metal_gate', 'ap_material', 'nanowires', 'germanium_sulfide'),
        ('Hi-Tech Electronics',), infinite=('gate_array',)),
    'Automation Components': Research(('circuit_board', 'relay', 'servo'), ('Advanced Electronics',), (INFINITE,)),
    'Battery Tech': Research(('batteries',), ('Oil Production Tech',), infinite=('electrolyte',)),

    # Late game
    'Drone Hubs': Research(('drone',), ('Construction Drones',)),
    'Construction Drones': Research((), ('Steel Making',)),
    'Rocket Tech': Research(
        ('rocket_control_units', 'fuel_cell', 'light_density_structures', 'rocket_parts', 'satellite', 'white_science'),
        ('Nanoelectronics',)),
    'Space Logistics': Research((), ('Rocket Tech',)),  # Infinite calls it Ascension Protocol
    'Dark Science': Research(('dark_science',), ('Space Logistics',), (INFINITE,)),
    'Nuclear Tech': Research(('nuclear',), ('Advanced Electronics',)),

    # Beacons
    'Beacon Tech': Research(('beacon_1',), ('Advanced Electronics',)),
    'Beacon Tech 2': Research(('beacon_2',), ('Beacon Tech',)),
    'Beacon Tech 3': Research(('beacon_3',), ('Beacon Tech 2',)),

    # Parcels and links
    'Assembly Parcel': Research(('assembly',), ('Basic Electronics',), (INFINITE,)),
    'Foundry Parcel': Research(('foundry',), ('Advanced Electronics',), (INFINITE,)),
    'Connection Extender': Research(('connection_extender',), ('Improved Electronics',), (INFINITE,)),
    'Patch Cables': Research(('patch_cable_1',), ('Connection Extender',), (INFINITE,)),
    'Patch Cables 2': Research(('patch_cable_2',), ('Patch Cables',), (INFINITE,)),
    'Connection Tech': Research(('connection_tech',), ('Edge Throughput Tier 1',), (EMPIRE,)),
    **_ladder('Edge Throughput Tier', 3, 'edge_throughput', (EMPIRE,)),
    **_ladder('Node Output Tech Tier', 5, 'node_output', (EMPIRE,), ('Edge Throughput Tier 1',)),
    **_ladder('Input/Output Parcels Limit Tier', 9, 'hub_ports', (EMPIRE,), ('Edge Throughput Tier 1',)),

    # Power use
    **_ladder('Energy Efficiency Tier', 20, 'energy_efficiency', BOTH),
}


def unlocked_by(mode: str) -> Dict[str, str]:
    """Part -> the research that unlocks it in this mode."""
    return {part: name for name, research in RESEARCH.items() for part in research.parts(mode)}
