from functools import lru_cache
from dataclasses import dataclass

from Core.errors import UnknownOption, lookup


# INFO: The bonus and power use of every beacon tier.
@dataclass(frozen=True)
class BeaconInfo:
    tier: str
    b_type: str
    extractor_beacon_quantity: int = 0
    producer_beacon_quantity: int = 0
    efficiency_bonus: float = 0.0

    _SPEED_BONUS = {
        "Tier 1": 0.04,
        "Tier 2": 0.08,
        "Tier 3": 0.16,
    }

    _ENERGY = {
        "Tier 1": 12,
        "Tier 2": 24,
        "Tier 3": 48,
    }

    def __post_init__(self):
        object.__setattr__(self, "b_type", self._normalize_type(self.b_type))
        object.__setattr__(self, "tier", self._normalize_tier(self.tier))
        object.__setattr__(self, "efficiency_bonus", self.efficiency(self.b_type, self.tier))

    @classmethod
    def _normalize_type(cls, t: str) -> str:
        v = (t or "").strip().capitalize()
        if v.startswith("Prod") or v == "Producer":
            return "Productivity"
        if v.startswith("Speed"):
            return "Speed"
        if v == "Extractor":
            return "Extractor"
        raise UnknownOption(f"Unknown beacon type '{t}'. Choose from: Speed, Productivity.")

    @classmethod
    def _normalize_tier(cls, tier: str) -> str:
        v = (tier or "").strip().title()
        lookup(cls._SPEED_BONUS, v, "beacon tier")
        return v

    @classmethod
    def speed_bonus(cls, tier: str) -> float:
        tier = cls._normalize_tier(tier)
        return cls._SPEED_BONUS[tier]

    @classmethod
    def productivity_bonus(cls, tier: str) -> float:
        return cls.speed_bonus(tier) / 2

    @classmethod
    def energy(cls, tier: str) -> int:
        return cls._ENERGY[cls._normalize_tier(tier)]

    @classmethod
    def efficiency(cls, b_type: str, tier: str) -> float:
        kind = cls._normalize_type(b_type)
        if kind == "Speed":
            return cls.speed_bonus(tier)
        if kind == "Productivity":
            return cls.productivity_bonus(tier)
        return 0.0

    @staticmethod
    @lru_cache(maxsize=None)
    def get_beacon_info(arg1: str, arg2: str) -> "BeaconInfo":
        tier_first = (arg1 or "").strip().title() in BeaconInfo._SPEED_BONUS
        tier, b_type = (arg1, arg2) if tier_first else (arg2, arg1)
        return BeaconInfo(tier, b_type)

    @staticmethod
    def resolve(arg1: str, arg2: str) -> float:
        return BeaconInfo.get_beacon_info(arg1, arg2).efficiency_bonus
