import math

from Core.Data import EXTRACTED_RESOURCES, BeaconInfo, Production_Chain
from Core.errors import InvalidInput, lookup, require_keys, require_number, require_whole
from Core.Logic.Nodes import TOLERANCE
from Core.Logic.Options import ParcelOption, parcels_needed, strong

MINED_PER_STEP = 50_000
YIELD_STEP = 0.01


# INFO: Tries every mix of miners and beacons in an extraction parcel.
class ExtEng:
    REQUIRED = ("df_raw", "min_yield", "ext_tier", "ext_bec_tier")

    CONNECTION_RANGES = [
        (3, (0, 4)),
        (2, (5, 10)),
        (1, (11, 16)),
    ]
    BASE_CONNECTIONS = 1

    NEAR_BEST = 0.95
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

        self.yields = {
            item: max(require_number(f"Yield of '{item}'", value, above=0), self.min_yield)
            for item, value in config.get("yields", {}).items()
        }
        for item in self.yields:
            lookup(self.recipes, item, "resource")

        self.bonus = {kind: BeaconInfo.efficiency(kind, self.bec_tier) for kind in ("Speed", "Productivity")}
        self.bec_energy = BeaconInfo.energy(self.bec_tier)

    def Connections(self, used_slots: int) -> int:
        for connections, (low, high) in self.CONNECTION_RANGES:
            if low <= used_slots <= high:
                return connections if self.connection_Tech else self.BASE_CONNECTIONS
        raise InvalidInput(f"An extraction parcel has {self.B_slots} slots, got {used_slots:g}.")

    def Yield(self, item: str) -> float:
        return self.yields.get(item, self.min_yield)

    def Setup(self, item: str, miners=None, beacons=0, beacon_type: str = "Speed", yield_=None) -> ParcelOption:
        recipe = lookup(self.recipes, item, "resource")
        beacons = require_whole("Beacons", beacons)
        miners = require_whole("Miners", self.B_slots - beacons if miners is None else miners, minimum=1)
        yield_ = self.Yield(item) if yield_ is None else yield_

        kind = BeaconInfo.kind(beacon_type)
        bonus = lookup(self.bonus, kind, "beacon type")
        output = self.Rate(item, miners, beacons, bonus, yield_)

        drains = recipe.get("Yield", True) and yield_ > self.min_yield + TOLERANCE
        free = self.tier * (1 + bonus * beacons if kind == "Productivity" else 1)
        speed = 1 + bonus * beacons if kind == "Speed" else 1

        return ParcelOption(
            recipe=item,
            buildings=miners,
            output=output,
            max_connections=self.Connections(miners + beacons),
            beacons=beacons,
            beacon_type=kind if beacons else None,
            energy=round(miners * recipe["Energy"] * speed + beacons * self.bec_energy, 6),
            mined=round(output / free, 6) if drains else 0.0,
            parcel="extraction",
            links={item: 1},
            idle=beacons * self.bec_energy,
        )

    # CALC_MATH: Rate = miners x output x beacon bonus x tier x yield. Oxygen ignores the yield.
    def Rate(self, item: str, miners: int, beacons: int, bonus: float, yield_: float) -> float:
        recipe = lookup(self.recipes, item, "resource")
        if miners + beacons > self.B_slots:
            raise InvalidInput(f"{miners:g} miners + {beacons:g} beacons don't fit in {self.B_slots} slots.")
        yield_ = yield_ if recipe.get("Yield", True) else 1
        return round(miners * recipe["output"] * (1 + bonus * beacons) * self.tier * yield_, 2)

    def Curve(self, item: str, beacon_type: str = "Speed") -> list[ParcelOption]:
        return [self.Setup(item, None, beacons, beacon_type) for beacons in range(self.B_slots)]

    def Setups(self, item: str) -> list[ParcelOption]:
        return [
            self.Setup(item, miners, beacons, kind)
            for miners in range(1, self.B_slots + 1)
            for beacons in range(self.B_slots - miners + 1)
            for kind in (self.bonus if beacons else ("Speed",))
        ]

    def Projected(self, item: str) -> dict[str, ParcelOption]:
        setups = self.Setups(item)
        near = strong(setups, self.NEAR_BEST)
        return {
            "Most output": min(setups, key=lambda o: (-o.output, o.energy)),
            "Near best": min(near, key=lambda o: (o.beacons, -o.output)),
            "Least power": min(strong(setups, self.MIN_SHARE), key=lambda o: (o.energy_each, -o.output)),
        }

    def Sim(self, item: str, option: ParcelOption, parcels: int = 1) -> list[tuple[int, float, float]]:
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
        return parcels_needed(self.Resource_List, self.Projected)
