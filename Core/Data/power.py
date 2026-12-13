import math
from dataclasses import dataclass, field
from typing import Any, Dict

from Core.Data.modes import EMPIRE, INFINITE
from Core.Data.parcels import PARCELS, ParcelType
from Core.errors import InvalidInput, require_whole

# The game uses them in this order. Coal plants slow down to fill what is left,
# reactors always run at full power.
SUPPLY_ORDER = ("solar", "nuclear", "coal")

# What you have without building anything. It drops once the gear press is unlocked.
FREE_ENERGY = 0.001
FREE_ENERGY_AT_START = 16


@dataclass(frozen=True)
class PowerSource:
    """One building that makes power. Beacons and energy efficiency don't change it."""
    name: str
    energy: float
    inputs: Dict[str, float] = field(default_factory=dict)
    outputs: Dict[str, float] = field(default_factory=dict)

    def parcel_energy(self, parcel: ParcelType) -> float:
        return self.energy * parcel.slots


COAL_PLANT = PowerSource("coal", 16, {"coal": 0.5}, {"coal_ash": 0.1})
SOLAR_ARRAY = PowerSource("solar", 16)

# INFO: Power you can build inside the factory
POWER_SOURCES: Dict[str, Dict[str, PowerSource]] = {
    EMPIRE: {"coal": COAL_PLANT},
    INFINITE: {"coal": COAL_PLANT, "solar": SOLAR_ARRAY},
}

# INFO: Factory Empire's solar hub takes a hex of its own. The bonus is per solar hub next to it.
SOLAR_HUB_ENERGY = 1000
SOLAR_HUB_BONUS = 0.25

# The buildings around a reactor, written like the recipes.
# Not in recipes.py because it is a loop: coolant has three makers, and two of
# them run on what the reactor gives back. Only thorium ore is used up.
NUCLEAR_LOOP: Dict[str, Dict[str, Any]] = {
    'thorium_miner': {'makes': 'thorium_ore', 'output': 1, 'Energy': 5},
    'thorium_refiner': {'makes': 'refined_thorium', 'thorium_ore': 9, 'output': 1, 'Energy': 8},
    'reactor_fuel_plant': {'makes': 'reactor_fuel', 'refined_thorium': 2, 'coolant': 24, 'output': 1, 'Energy': 10},
    'fuel_recycler': {'makes': 'coolant', 'used_fuel': 0.025, 'output': 4, 'Energy': 6},
    'coolant_recycler': {'makes': 'coolant', 'used_coolant': 0.15, 'output': 6, 'Energy': 4},
    # Only needed for the first fill. The loop can't start without coolant.
    'coolant_plant': {'makes': 'coolant', 'graphene': 1, 'petroleum_barrel': 1, 'output': 1, 'Energy': 0},
}


@dataclass(frozen=True)
class Reactor:
    """One reactor parcel. Cores, exchangers and turbines share its slots."""
    cores: int
    exchangers: int
    turbines: int
    parcel: ParcelType = PARCELS[EMPIRE]["production"]

    COOLANT = 80          # per exchanger. The parcel has to hold it for all of them at once.
    USED_COOLANT = 2      # per exchanger
    USED_FUEL = 0.15      # per fuel
    LOOP_LINKS = 4        # fuel and coolant in, used fuel and used coolant out

    def __post_init__(self):
        require_whole("Cores", self.cores, minimum=1)
        require_whole("Heat exchangers", self.exchangers, minimum=0)
        require_whole("Turbines", self.turbines, minimum=0)
        most = int(self.parcel.storage // self.COOLANT)
        if self.exchangers > most:
            raise InvalidInput(
                f"A {self.parcel.name} parcel holds coolant for {most} heat exchangers, got {self.exchangers}."
            )
        used = self.cores + self.exchangers + self.turbines
        links = self.LOOP_LINKS if self.exchangers else 2
        slots = self.parcel.room(links, connection_tech=True, extenders=True)
        if used > slots:
            raise InvalidInput(f"This reactor can use {slots} slots, got {used}.")

    @property
    def fuel(self) -> float:
        return round(0.5 * self.cores ** 2.1, 2)

    @property
    def energy(self) -> int:
        """Power at full coolant and fuel. Without a turbine it is 0."""
        heat = 100 * self.cores + 30 * self.cores ** 2 + 4 * self.cores ** 3
        moved = self.exchangers / 26 + 0.35 * (0.75 * math.tanh(0.5 * self.exchangers) + 0.25)
        turned = (self.turbines / 26) ** 0.25
        return math.floor(140 * heat * moved * turned + 0.5)

    @property
    def inputs(self) -> Dict[str, float]:
        return {"reactor_fuel": self.fuel, "coolant": self.COOLANT * self.exchangers}

    @property
    def outputs(self) -> Dict[str, float]:
        return {"used_fuel": self.fuel * self.USED_FUEL, "used_coolant": self.USED_COOLANT * self.exchangers}

    @property
    def thorium_ore(self) -> float:
        return (
            self.fuel * NUCLEAR_LOOP['reactor_fuel_plant']['refined_thorium']
            * NUCLEAR_LOOP['thorium_refiner']['thorium_ore']
        )

    @property
    def support(self) -> Dict[str, float]:
        """Buildings that keep the loop running. The thorium ore comes from a Source or a hub."""
        return {
            'thorium_refiner': self.fuel * NUCLEAR_LOOP['reactor_fuel_plant']['refined_thorium'],
            'reactor_fuel_plant': self.fuel,
            'fuel_recycler': self.outputs["used_fuel"] / NUCLEAR_LOOP['fuel_recycler']['used_fuel'],
            'coolant_recycler': self.outputs["used_coolant"] / NUCLEAR_LOOP['coolant_recycler']['used_coolant'],
        }

    @property
    def support_energy(self) -> float:
        """Power the support buildings use, before the energy efficiency upgrade."""
        return sum(count * NUCLEAR_LOOP[building]['Energy'] for building, count in self.support.items())
