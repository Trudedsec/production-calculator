from Core.Data import recipes
import math

class Extractor:

    def __init__(self,config: dict):
        self.building_SL = 16
        self.used_slots =  max(1, min(self.building_SL, 16))
        self.Initial_Con = 0
        self.Initial_Con = max(0, min(0, 3))
        self.Resource_List = config["df_raw"]
        self.yield_ = config["min_yield"]
        self.initial_R = config["initial_R"]
        self.initial_Qty = config["initial_Qty"]
        self.Initial_Bec_Qty = config["Initial_Ext_Bec_Qty"]
        self.extracted = recipes.EXTRACTED_RESOURCES
        self.tier = config["ext_tier"]
        self.beacon_efficiency = config["ext_eff_bonus"]

        self.user_results = {} # type: ignore
        self.system_results ={} # type: ignore

    def Rate(self, used_slots=None, Bec_Qty=None):
        """Compute total building output rate.
        Formula: building_rate = used_slots * (1 + beacon_efficiency * beacons) * ((1 + tier) * yield)"""
        if used_slots is None:
            used_slots = self.building_SL - (Bec_Qty if Bec_Qty is not None else self.Initial_Bec_Qty)

        if Bec_Qty is not None:
            total_efficiency = (self.beacon_efficiency * Bec_Qty) + 1
        else:
            total_efficiency = (self.beacon_efficiency * self.Initial_Bec_Qty) + 1

        building_eff = used_slots * total_efficiency
        Slot_Rate = building_eff * ((1 + self.tier) * self.yield_)

        if len(str(Slot_Rate).split(".")[1]) > 4:
                Slot_Rate = round(Slot_Rate, 2)

        building_Rate = used_slots * Slot_Rate
        return building_Rate


    def extractors_needed(self) -> dict[str, int]:
        """Return how many extractors are required for the desired output."""
        rate = self.Rate()

        needed = math.ceil(self.initial_Qty / rate)

        result = {self.initial_R: needed}
        self.user_results["extractors_needed"] = result
        return result

    def Engine(self,Slot_Rate):
        for ingredient, qty in self.Resource_List:
            continue
