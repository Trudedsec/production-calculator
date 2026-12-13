from functools import lru_cache
from dataclasses import dataclass

from Core.errors import UnknownOption, lookup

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

    _ALLOWED_TIERS = ("Tier 1", "Tier 2", "Tier 3")

    def __post_init__(self):
        object.__setattr__(self, "b_type", self._normalize_type(self.b_type))
        object.__setattr__(self, "tier", self._normalize_tier(self.tier))
        object.__setattr__(self, "efficiency_bonus", self._calc_efficiency(self.b_type, self.tier))

    @classmethod
    def _normalize_type(cls, t: str) -> str:
        v = (t or "").strip().capitalize()
        if v.startswith("Prod") or v == "Producer":
            return "Productivity"
        if v.startswith("Speed"):
            return "Speed"
        if v == "Extractor":  # kept for future use; returns 0 bonus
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
        b = cls._normalize_type(b_type)
        tier = cls._normalize_tier(tier)
        if b == "Speed":
            return cls.speed_bonus(tier)
        if b == "Productivity":
            return cls.productivity_bonus(tier)
        return 0.0

    def _calc_efficiency(self, b_type: str, tier: str) -> float:
        return self.efficiency(b_type, tier)

    def BP_Efficiency(self) -> float:
        """Beacon Production Efficiency = half of Speed for this instance's tier."""
        return self.productivity_bonus(self.tier)

    def as_dict(self) -> dict:
        return {
            "beacon_type": self.b_type,
            "tier": self.tier,
            "efficiency_bonus": self.efficiency_bonus,
            "extractor_beacon_quantity": self.extractor_beacon_quantity,
            "producer_beacon_quantity": self.producer_beacon_quantity,
        }

    @classmethod
    def from_dict(cls, d: dict):
        return cls(
            tier=d.get("beacon_tier") or d.get("tier", "Tier 1"),
            b_type=d.get("beacon_type") or d.get("producer_beacon_type") or d.get("extractor_beacon_type") or "Speed",
            extractor_beacon_quantity=d.get("extractor_beacon_quantity", 0),
            producer_beacon_quantity=d.get("producer_beacon_quantity", 0),
        )

    @staticmethod
    @lru_cache(maxsize=None)
    def get_beacon_info(arg1: str, arg2: str) -> "BeaconInfo":
        """Cached factory that accepts the tier and type in either order."""
        tier_first = (arg1 or "").strip().title() in BeaconInfo._ALLOWED_TIERS
        tier, b_type = (arg1, arg2) if tier_first else (arg2, arg1)
        return BeaconInfo(tier, b_type)

    @staticmethod
    def resolve(arg1: str, arg2: str) -> float:
        beacon = BeaconInfo.get_beacon_info(arg1, arg2)
        return beacon.efficiency_bonus