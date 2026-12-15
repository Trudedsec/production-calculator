import math

from Core.Data.recipes import Production_Chain
from Core.errors import InvalidInput, require_keys, require_number


# INFO: One parcel of miners.
class Extractor:
    REQUIRED = (
        "df_raw", "min_yield", "initial_R", "initial_Qty",
        "Initial_Ext_Bec_Qty", "ext_tier", "ext_eff_bonus",
    )

    def __init__(self,config: dict):
        require_keys(config, self.REQUIRED, "Extractor")
        self.building_SL = 16
        self.Resource_List = config["df_raw"]
        self.yield_ = require_number("min_yield", config["min_yield"], above=0)
        self.initial_R = config["initial_R"]
        self.initial_Qty = require_number("initial_Qty", config["initial_Qty"], above=0)
        self.Initial_Bec_Qty = config["Initial_Ext_Bec_Qty"]
        recipe = Production_Chain().get_recipe(self.initial_R)
        self.base_output = recipe["output"]
        self.uses_yield = recipe.get("Yield", True)
        self.tier = require_number("ext_tier", config["ext_tier"], above=0)
        self.beacon_efficiency = require_number("ext_eff_bonus", config["ext_eff_bonus"], minimum=0)

    # CALC_MATH: Rate = miners x output x beacon bonus x tier x yield.
    def Rate(self, used_slots=None, Bec_Qty=None):
        beacons = Bec_Qty if Bec_Qty is not None else self.Initial_Bec_Qty
        beacons = require_number("Beacons", beacons, minimum=0)

        if used_slots is None:
            used_slots = self.building_SL - beacons
        miners = require_number("Miners", used_slots, above=0)

        if miners + beacons > self.building_SL:
            raise InvalidInput(
                f"{miners:g} miners + {beacons:g} beacons don't fit in {self.building_SL} slots."
            )

        beacon_bonus = 1 + self.beacon_efficiency * beacons
        yield_ = self.yield_ if self.uses_yield else 1
        return round(miners * self.base_output * beacon_bonus * self.tier * yield_, 2)

    def extractors_needed(self) -> dict[str, int]:
        return {self.initial_R: math.ceil(self.initial_Qty / self.Rate())}
