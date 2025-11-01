from functools import lru_cache
from dataclasses import dataclass

@dataclass(frozen=True)
class BeaconInfo:
    """Minimal 'librarian' for beacon data.

    - tier: 'Tier 1' | 'Tier 2' | 'Tier 3'
    - b_type: 'Speed' | 'Productivity' (Producer -> Productivity)

    Rules:
      * Speed bonus is table-driven by tier.
      * Productivity bonus is always HALF of Speed for the same tier.
    """
    tier: str
    b_type: str
    extractor_beacon_quantity: int = 0
    producer_beacon_quantity: int = 0
    efficiency_bonus: float = 0.0

    # Speed bonuses by tier
    _SPEED_BONUS = {
        "Tier 1": 0.04,
        "Tier 2": 0.08,
        "Tier 3": 0.16,
    }

    _ALLOWED_TIERS = ("Tier 1", "Tier 2", "Tier 3")

    def __post_init__(self):
        self.b_type = self._normalize_type(self.b_type)
        self.tier   = self._normalize_tier(self.tier)
        self.efficiency_bonus = self._calc_efficiency(self.b_type, self.tier)

    # ---- Normalizers -----------------------------------------------------
    @classmethod
    def _normalize_type(cls, t: str) -> str:
        v = (t or "").strip().capitalize()
        # common aliases/back-compat
        if v.startswith("Prod") or v == "Producer":
            return "Productivity"
        if v.startswith("Speed"):
            return "Speed"
        if v == "Extractor":  # kept for future use; returns 0 bonus
            return "Extractor"
        raise ValueError(f"Unknown beacon type: {t}")

    @classmethod
    def _normalize_tier(cls, tier: str) -> str:
        v = (tier or "").strip().title()
        if v in cls._ALLOWED_TIERS:
            return v
        raise ValueError(f"Unknown tier: {tier}")

    # ---- Public lookups --------------------------------------------------
    @classmethod
    def speed_bonus(cls, tier: str) -> float:
        tier = cls._normalize_tier(tier)
        return cls._SPEED_BONUS.get(tier, 0.0)

    @classmethod
    def productivity_bonus(cls, tier: str) -> float:
        return cls.speed_bonus(tier) / 2

    @classmethod
    def efficiency(cls, b_type: str, tier: str) -> float:
        b = cls._normalize_type(b_type)
        tier = cls._normalize_tier(tier)
        if b == "Speed":
            return cls.speed_bonus(tier)
        if b == "Productivity":
            return cls.productivity_bonus(tier)
        return 0.0

    # ---- Instance helpers ------------------------------------------------
    def _calc_efficiency(self, b_type: str, tier: str) -> float:
        return self.efficiency(b_type, tier)

    def BP_Efficiency(self) -> float:
        """Beacon Production Efficiency = half of Speed for this instance's tier."""
        return self.productivity_bonus(self.tier)

    # adapters for old call sites -----------------------------------------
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
        """Cached factory that dynamically detects argument order."""
        # Normalize capitalization and trim
        a1, a2 = (arg1 or "").strip().title(), (arg2 or "").strip().title()

        # The valid tiers and types from the class
        tiers = BeaconInfo._ALLOWED_TIERS
        types = ("Speed", "Productivity", "Producer", "Extractor")

        # Determine which is which
        if a1 in tiers and a2 in types:
            tier, b_type = a1, a2
        elif a2 in tiers and a1 in types:
            b_type, tier = a1, a2
        else:
            # Try to interpret using normalization rules (fallback)
            try:
                b_type = BeaconInfo._normalize_type(a1)
                tier = BeaconInfo._normalize_tier(a2)
            except Exception:
                b_type = BeaconInfo._normalize_type(a2)
                tier = BeaconInfo._normalize_tier(a1)

        return BeaconInfo(tier, b_type)
