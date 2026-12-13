import math

from Core.Data.beacons import BeaconInfo
from Core.Data.recipes import EXTRACTED_RESOURCES, Production_Chain
from Core.errors import InvalidInput, lookup, require_keys, require_number, require_whole
from Core.Logic.Extraction import Extractor
from Core.Logic.Nodes import TOLERANCE
from Core.Logic.Options import ParcelOption

MINED_PER_STEP = 50_000
YIELD_STEP = 0.01


class ExtEng:
    """Parcels with miners. 0.9 has no research that unlocks them, so the factory plans use SupEng."""
    REQUIRED = ("df_raw", "min_yield", "ext_tier", "ext_bec_tier")

    # (connections, (from, to) used slots). Beacons use slots too.
    CONNECTION_RANGES = [
        (3, (0, 4)),
        (2, (5, 10)),
        (1, (11, 16)),
    ]
    BASE_CONNECTIONS = 1  # at any size, before the connection tech is researched

    # "Near best" is the fewest beacons that still reach this share of the peak
    NEAR_BEST = 0.95
    # "Least power" skips setups that make less than this share of the peak
    MIN_SHARE = 0.5

    def __init__(self, config: dict):
        require_keys(config, self.REQUIRED, "ExtEng")
        self.B_slots = 16
        self.Resource_List = config["df_raw"]
        self.min_yield = require_number("min_yield", config["min_yield"], above=0)
        self.tier = require_number("ext_tier", config["ext_tier"], above=0)
        self.bec_tier = config["ext_bec_tier"]
        self.connection_Tech = config.get("connection_Tech", True)

        chain = Production_Chain()
        self.recipes = {item: chain.get_recipe(item) for item in EXTRACTED_RESOURCES}

        # Today's yield per resource. Anything not listed counts as min yield.
        self.yields = {
            item: max(require_number(f"Yield of '{item}'", value, above=0), self.min_yield)
            for item, value in config.get("yields", {}).items()
        }
        for item in self.yields:
            lookup(self.recipes, item, "resource")

        self.bonus = {kind: BeaconInfo.efficiency(kind, self.bec_tier) for kind in ("Speed", "Productivity")}
        self.bec_energy = BeaconInfo.energy(self.bec_tier)

    def Connections(self, used_slots: int) -> int:
        """Links a parcel may have with this many slots in use."""
        for connections, (low, high) in self.CONNECTION_RANGES:
            if low <= used_slots <= high:
                return connections if self.connection_Tech else self.BASE_CONNECTIONS
        raise InvalidInput(f"An extraction parcel has {self.B_slots} slots, got {used_slots:g}.")

    def Yield(self, item: str) -> float:
        return self.yields.get(item, self.min_yield)

    def Setup(self, item: str, miners=None, beacons=0, beacon_type: str = "Speed", yield_=None) -> ParcelOption:
        """One parcel, worked out. Without a miner count, miners fill the free slots."""
        miner_energy = lookup(self.recipes, item, "resource")["Energy"]
        beacons = require_whole("Beacons", beacons)
        miners = require_whole("Miners", self.B_slots - beacons if miners is None else miners, minimum=1)
        yield_ = self.Yield(item) if yield_ is None else yield_

        kind = BeaconInfo._normalize_type(beacon_type)
        bonus = lookup(self.bonus, kind, "beacon type")
        extractor = Extractor({
            "df_raw": self.Resource_List, "initial_R": item, "initial_Qty": 1, "min_yield": yield_,
            "Initial_Ext_Bec_Qty": beacons, "ext_tier": self.tier, "ext_eff_bonus": bonus,
        })
        output = extractor.Rate(miners, beacons)

        drains = extractor.uses_yield and yield_ > self.min_yield + TOLERANCE
        free = self.tier * (1 + bonus * beacons if kind == "Productivity" else 1)
        speed = 1 + bonus * beacons if kind == "Speed" else 1

        return ParcelOption(
            recipe=item,
            buildings=miners,
            output=output,
            max_connections=self.Connections(miners + beacons),
            beacons=beacons,
            beacon_type=kind if beacons else None,
            energy=round(miners * miner_energy * speed + beacons * self.bec_energy, 6),
            mined=round(output / free, 6) if drains else 0.0,
            parcel="extraction",
            links={item: 1},
            idle=beacons * self.bec_energy,
        )

    def Curve(self, item: str, beacon_type: str = "Speed") -> list[ParcelOption]:
        """The parabola: a full parcel with 0, 1, 2 ... 15 beacons."""
        return [self.Setup(item, None, beacons, beacon_type) for beacons in range(self.B_slots)]

    def Setups(self, item: str) -> list[ParcelOption]:
        """Every parcel that works."""
        return [
            self.Setup(item, miners, beacons, kind)
            for miners in range(1, self.B_slots + 1)
            for beacons in range(self.B_slots - miners + 1)
            for kind in (self.bonus if beacons else ("Speed",))
        ]

    def Projected(self, item: str) -> dict[str, ParcelOption]:
        """3 ways to build it. One setup can win more than one of them."""
        setups = self.Setups(item)
        best = max(option.output for option in setups)

        def power(option):
            return round(option.energy / option.output, 6)

        near = [option for option in setups if option.output >= best * self.NEAR_BEST]
        strong = [option for option in setups if option.output >= best * self.MIN_SHARE]
        return {
            "Most output": min(setups, key=lambda o: (-o.output, o.energy)),
            "Near best": min(near, key=lambda o: (o.beacons, -o.output)),
            "Least power": min(strong, key=lambda o: (power(o), -o.output)),
        }

    def Sim(self, item: str, option: ParcelOption, parcels: int = 1) -> list[tuple[int, float, float]]:
        """Run `parcels` of this setup until the resource reaches min yield.

        Returns (tick, yield, total output) each time the yield drops. Counts
        only these parcels, starting right after a drop.
        """
        parcels = require_whole("Parcels", parcels, minimum=1)
        if option.recipe != item:
            raise InvalidInput(f"That setup is for '{option.recipe}', not '{item}'.")

        tick, yield_, steps = 0.0, self.Yield(item), []
        while True:
            now = self.Setup(item, option.buildings, option.beacons, option.beacon_type or "Speed", yield_)
            steps.append((math.ceil(tick), yield_, round(now.output * parcels, 2)))
            if now.mined <= 0:
                return steps
            tick += MINED_PER_STEP / (now.mined * parcels)
            yield_ = max(round(yield_ - YIELD_STEP, 2), self.min_yield)

    def extractors_needed(self) -> dict[str, dict[str, int]]:
        """Parcels each projected option takes for every item in df_raw."""
        return {
            item: {
                name: math.ceil(require_number(f"Quantity of '{item}'", qty, above=0) / option.output - TOLERANCE)
                for name, option in self.Projected(item).items()
            }
            for item, qty in self.Resource_List
        }
