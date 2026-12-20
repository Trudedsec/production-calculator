import re

from Core.errors import UnknownOption, lookup

SPEED_BONUS = {"Tier 1": 0.04, "Tier 2": 0.08, "Tier 3": 0.16}
BEACON_ENERGY = {"Tier 1": 12, "Tier 2": 24, "Tier 3": 48}
# INFO: What one beacon of a tier costs to build; speed and productivity cost the same.
BEACON_COST = {
    "Tier 1": {"steel": 100, "gen2_chip": 100},
    "Tier 2": {"steel": 350, "gen3_chip": 350},
    "Tier 3": {"steel": 1000, "gen4_chip": 1000},
}


# INFO: The bonus and power use of every beacon tier.
class BeaconInfo:
    @staticmethod
    def kind(name: str) -> str:
        found = (name or "").strip().capitalize()
        if found.startswith("Prod"):
            return "Productivity"
        if found.startswith("Speed"):
            return "Speed"
        if found == "Extractor":
            return found
        raise UnknownOption(f"Unknown beacon type '{name}'. Choose from: Speed, Productivity.")

    @staticmethod
    def tier(name: str) -> str:
        found = (name or "").strip().title()
        lookup(SPEED_BONUS, found, "beacon tier")
        return found

    # CALC_MATH: Speed beacons give the tier's bonus, productivity beacons half of it. Takes the two in either order.
    @classmethod
    def efficiency(cls, kind: str, tier: str) -> float:
        if (kind or "").strip().title() in SPEED_BONUS:
            kind, tier = tier, kind
        bonus = SPEED_BONUS[cls.tier(tier)]
        return {"Speed": bonus, "Productivity": bonus / 2}.get(cls.kind(kind), 0.0)

    @classmethod
    def building(cls, kind: str, tier: str) -> str:
        return f"{cls.kind(kind).lower()}BeaconT{cls.tier(tier).split()[-1]}"

    # INFO: The kind and tier of a beacon from the game's building id, or None for any other building.
    @staticmethod
    def from_building(building: str) -> tuple[str, str] | None:
        found = re.fullmatch(r"(speed|productivity)BeaconT(\d)", building)
        return (found[1].capitalize(), f"Tier {found[2]}") if found and f"Tier {found[2]}" in SPEED_BONUS else None

    @classmethod
    def energy(cls, tier: str) -> int:
        return BEACON_ENERGY[cls.tier(tier)]
