import math

from Core.Data import recipes
from Core.errors import InvalidInput, require_keys, require_number

class Extractor:
    REQUIRED = (
        "df_raw", "min_yield", "initial_R", "initial_Qty",
        "Initial_Ext_Bec_Qty", "ext_tier", "ext_eff_bonus",
    )

    def __init__(self,config: dict):
        require_keys(config, self.REQUIRED, "Extractor")
        self.building_SL = 16
        self.Initial_Con = 0
        self.Initial_Con = max(0, min(config.get("Initial_Con", 0), 3))
        self.Resource_List = config["df_raw"]
        self.yield_ = require_number("min_yield", config["min_yield"], above=0)
        self.initial_R = config["initial_R"]
        self.initial_Qty = require_number("initial_Qty", config["initial_Qty"], above=0)
        self.Initial_Bec_Qty = config["Initial_Ext_Bec_Qty"]
        self.extracted = recipes.EXTRACTED_RESOURCES
        recipe = recipes.Production_Chain().get_recipe(self.initial_R)
        self.base_output = recipe["output"]
        self.uses_yield = recipe.get("Yield", True)
        self.tier = require_number("ext_tier", config["ext_tier"], above=0)
        self.beacon_efficiency = require_number("ext_eff_bonus", config["ext_eff_bonus"], minimum=0)

        self.user_results = {} # type: ignore
        self.system_results ={} # type: ignore

    def Rate(self, used_slots=None, Bec_Qty=None):
        """Formula:
            building_rate = miners * base_output * (1 + beacon_efficiency * beacons) * (tier * yield)
        Resources tagged 'Yield': False always count as yield 1.
        """
        beacons = Bec_Qty if Bec_Qty is not None else self.Initial_Bec_Qty
        beacons = require_number("Beacons", beacons, minimum=0)

        # No miner count given: fill every slot the beacons don't use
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

    def optimize_binary(self, low=0, high=None):
        if high is None:
                high = self.building_SL - 6

        while low < high:
            mid = (low + high) // 2
            rate_mid = self.Rate(Bec_Qty=mid)
            rate_next = self.Rate(Bec_Qty=mid + 1)

            if rate_mid < rate_next:
                low = mid + 1
            else:
                high = mid

        best_beacons = low
        best_rate = self.Rate(Bec_Qty=best_beacons)

        return {
            "best_beacons": best_beacons,
            "best_rate": round(best_rate, 2)
        }


    def extractors_needed(self) -> dict[str, int]:
        rate = self.Rate()
        needed = math.ceil(self.initial_Qty / rate)
        result = {self.initial_R: needed}
        self.user_results["extractors_needed"] = result
        return result

