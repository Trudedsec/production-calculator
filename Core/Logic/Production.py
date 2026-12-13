from Core.Data.beacons import BeaconInfo
from Core.Data.recipes import Production_Chain, ingredients_of
from Core.errors import InvalidInput, NoUsableOption, lookup, require_keys, require_whole
from Core.Logic.Nodes import STORAGE, TOLERANCE
from Core.Logic.Optimizer import ParcelOption


class Producer:
    # "limits" is the NodeLimits of the node that feeds the parcel
    REQUIRED = ("df_prod", "prod_bec_qty", "prod_bec_tier", "limits")

    # (connections, (from, to) used slots). Beacons use slots too.
    CONNECTION_RANGES = [
        (8, (0, 2)),
        (7, (3, 8)),
        (6, (9, 14)),
        (5, (15, 20)),
        (4, (21, 26)),
        (3, (27, 32)),
    ]
    BASE_CONNECTIONS = 3  # at any size, before the connection tech is researched

    def __init__(self, config: dict):
        require_keys(config, self.REQUIRED, "Producer")
        self.B_slots = 32
        self.Resource_List = config["df_prod"]
        self.bec_qty = config["prod_bec_qty"]
        self.bec_tier = config["prod_bec_tier"]
        self.limits = config["limits"]
        self.connection_Tech = config.get("connection_Tech", True)

        self.chain = Production_Chain()
        self.bonus = {kind: BeaconInfo.efficiency(kind, self.bec_tier) for kind in ("Speed", "Productivity")}
        self.bec_energy = BeaconInfo.energy(self.bec_tier)

    def Connections(self, used_slots: int) -> int:
        """Links a parcel may have with this many slots in use."""
        for connections, (low, high) in self.CONNECTION_RANGES:
            if low <= used_slots <= high:
                return connections if self.connection_Tech else self.BASE_CONNECTIONS
        raise InvalidInput(f"A production parcel has {self.B_slots} slots, got {used_slots:g}.")

    def Con_Req(self, recipe: dict[str, float]) -> tuple[int, int]:
        """(links needed, most slots that still allow them): one per input, one for the output.

        This is the minimum. Setup() adds links when one can't carry an input.
        """
        needed = 1 + len(ingredients_of(recipe))
        fits = [slots for slots in range(1, self.B_slots + 1) if self.Connections(slots) >= needed]
        if not fits:
            raise NoUsableOption(f"The recipe needs {needed} links, but a parcel can't have that many yet.")
        return needed, max(fits)

    def Setup(self, item: str, makers=None, Bec_Qty=None, beacon_type: str = "Speed") -> ParcelOption:
        """One parcel, worked out. Left empty: your beacon count, and makers in every other slot."""
        recipe = self.chain.get_recipe(item)
        ingredients = ingredients_of(recipe)
        if not ingredients:
            raise InvalidInput(f"'{item}' is mined, not made. Use the Extractor for it.")

        beacons = require_whole("Beacons", self.bec_qty if Bec_Qty is None else Bec_Qty, minimum=0)
        if makers is None:
            makers = self.Con_Req(recipe)[1] - beacons
        makers = require_whole("Makers", makers, minimum=1)

        kind = BeaconInfo._normalize_type(beacon_type)
        bonus = lookup(self.bonus, kind, "beacon type") * beacons
        speed = 1 + bonus if kind == "Speed" else 1.0

        for name, qty in ingredients.items():
            if makers * qty * speed > STORAGE + TOLERANCE:
                raise InvalidInput(
                    f"{makers} makers of '{item}' take {makers * qty * speed:g} {name}, "
                    f"but a parcel holds {STORAGE:g}."
                )

        full_output = makers * recipe["output"] * (1 + bonus)
        output = min(full_output, STORAGE)
        running = speed * output / full_output  # below `speed` when the output is blocked

        option = ParcelOption(
            recipe=item,
            buildings=makers,
            output=round(output, 6),
            max_connections=self.Connections(makers + beacons),
            inputs={name: round(makers * qty * running, 6) for name, qty in ingredients.items()},
            beacons=beacons,
            beacon_type=kind if beacons else None,
            energy=round(makers * recipe["Energy"] * running + beacons * self.bec_energy, 6),
        )
        links = option.connections(self.limits)
        if links > option.max_connections:
            raise InvalidInput(
                f"{makers} makers + {beacons} beacons of '{item}' need {links} links, "
                f"but {makers + beacons} used slots allow {option.max_connections}."
            )
        return option
