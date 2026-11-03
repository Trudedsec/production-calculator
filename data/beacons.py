from dataclasses import dataclass
from enum import Enum

@dataclass
class BeaconSettings:
    tier: str
    efficiency_bonus: float = 0.0
    extractor_beacon_quantity: int = 0
    producer_beacon_quantity: int = 0
    # input_cost_increase: float = 0.0

class BeaconTier(Enum):
    TIER_1 = 'Tier 1'
    TIER_2 = 'Tier 2'
    TIER_3 = 'Tier 3'

class BeaconType(Enum):
    EXTRACTOR = 'Extractor'
    PRODUCER = 'Producer'
    SPEED = 'Speed'

# NOTE: Maps bonuses by type and tier.
EFFICIENCY_BONUSES = {
    BeaconType.SPEED: {
        BeaconTier.TIER_1: 0.04,
        BeaconTier.TIER_2: 0.08,
        BeaconTier.TIER_3: 0.16
    },
    BeaconType.PRODUCER: {
        BeaconTier.TIER_1: 0.02,
        BeaconTier.TIER_2: 0.04,
        BeaconTier.TIER_3: 0.08
    }
}

# NOTE: Maps input cost increase by tier for SPEED beacons.
INPUT_COST_INCREASE = {
    BeaconTier.TIER_1: 0.05,
    BeaconTier.TIER_2: 0.10,
    BeaconTier.TIER_3: 0.20
}

# NOTE: Manages beacon configurations.
class BeaconManager:
    def __init__(self):
        self.settings = None
        self.efficiency_bonus = 0.0
        # self.input_cost_increase = 0.0
        self.type = None

    def set_beacon_settings(self, beacon_type: BeaconType, tier: BeaconTier, extractor_qty=0, producer_qty=0):
        self.type = beacon_type
        self.settings = {
            'tier': tier,
            'extractor_quantity': extractor_qty,
            'producer_quantity': producer_qty
        }
        self.update_efficiency_bonus()

    def update_efficiency_bonus(self):
        if not self.type or not self.settings:
            raise ValueError("Beacon type or settings not set.")

        tier = self.settings['tier']
        self.efficiency_bonus = EFFICIENCY_BONUSES.get(self.type, {}).get(tier, 0)

        # Add IN_Cost calculation only for SPEED beacons
        # if self.type == BeaconType.SPEED:
        #     self.input_cost_increase = INPUT_COST_INCREASE.get(tier, 0)
        # else:
        #     self.input_cost_increase = 0.0



    # NOTE: Returns current settings.
    def get_beacon_data(self) -> BeaconSettings:
        return BeaconSettings(
            efficiency_bonus=self.efficiency_bonus,
            extractor_beacon_quantity=self.settings['extractor_quantity'],
            producer_beacon_quantity=self.settings['producer_quantity'],
            tier=self.settings['tier'],
            # input_cost_increase=self.input_cost_increase
        )

# NOTE: Interface for managing beacons.
class Beacons:
    def __init__(self):
        self.beacon_manager = BeaconManager()

    def set_beacon_settings(self, beacon_tier, extractor_type, producer_type, extractor_qty, producer_qty):
        tier = BeaconTier(beacon_tier)

        # NOTE: Determines the type.
        if producer_type == 'Producer':
            beacon_type = BeaconType.PRODUCER
        elif extractor_type == 'Extractor':
            beacon_type = BeaconType.EXTRACTOR
        else:
            beacon_type = BeaconType.SPEED

        self.beacon_manager.set_beacon_settings(beacon_type, tier, extractor_qty, producer_qty)

    def set_beacon_settings_from_dict(self, settings: dict):
        beacon_tier = settings.get('beacon_tier', 'Tier 1')
        extractor_type = settings.get('extractor_beacon_type', 'Speed')
        producer_type = settings.get('producer_beacon_type', 'Producer')
        extractor_qty = settings.get('extractor_beacon_quantity', 0)
        producer_qty = settings.get('producer_beacon_quantity', 0)

        self.set_beacon_settings(beacon_tier, extractor_type, producer_type, extractor_qty, producer_qty)

    def get_beacon_data(self) -> BeaconSettings:
        return self.beacon_manager.get_beacon_data()
