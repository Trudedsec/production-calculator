import sys
import os
import logging
from typing import Dict, Optional, Union
from dataclasses import dataclass
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from root.data.recipes import Production_Chain # type: ignore
from root.data.upgrades import TechUpgrades # type: ignore
from root.data.beacons import BeaconSettings # type: ignore
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')


class Extractors:
    TOTAL_SLOTS = 16

    def __init__(self, recipe_name: str, target_amount: float, min_yield: float, production_chain: Production_Chain, beacons_instance: Optional[BeaconSettings] = None, upgrades_instance: Optional[TechUpgrades] = None):

        self.recipe_name = recipe_name
        self.target_amount = target_amount
        self.min_yield = min_yield    # take whole numbers
        self.production_chain = production_chain
        self.beacons = beacons_instance
        self.upgrades = upgrades_instance
        self.recipe = self.production_chain.get_recipe(recipe_name)
        from typing import Union
        self.results_log: Dict[str, Union[float, int, Dict[str, int]]] = {}

        if beacons_instance:
            beacon_data = beacons_instance.get_beacon_data() # type: ignore
            self.efficiency_bonus = beacon_data.efficiency_bonus
            self.num_extractors = self.TOTAL_SLOTS - beacon_data.extractor_beacon_quantity
        else:
            self.efficiency_bonus = 0
            self.num_extractors = self.TOTAL_SLOTS

        self.extraction_tier = upgrades_instance.extraction_tier if upgrades_instance else 1.0
        self.boosted_rate = self.calculate_max_output()
        self.num_extractors = self.TOTAL_SLOTS - (self.beacons.beacon_manager.settings['extractor_quantity']) # type: ignore
        self.cache_file_path = os.path.join(os.path.dirname(__file__), 'Temp', f"{self.recipe_name}_cache.txt")

    @property
    def ext_slots(self):
        return self.num_extractors

    async def set_beacon_settings_from_data(self, beacon_settings: BeaconSettings) -> None:
        self.efficiency_bonus = beacon_settings.efficiency_bonus

    async def set_upgrade_settings_from_data(self, upgrade_settings: TechUpgrades) -> None:
        self.extraction_tier = upgrade_settings.extraction_tier
        self.edge_throughput = upgrade_settings.edge_throughput
        self.energy_efficiency = upgrade_settings.energy_efficiency
        self.tech_tier = upgrade_settings.node_output_tech

    def calculate_max_output(self) -> float:
        num_extractors = self.num_extractors
        output_threshold = self.min_yield * self.extraction_tier # type: ignore
        n_rate = output_threshold * num_extractors
        if len(str(n_rate).split('.')[1]) > 4:
            n_rate = round(n_rate, 2)
        total_efficiency_bonus = self.beacons.beacon_manager.settings['extractor_quantity'] * self.efficiency_bonus if self.beacons else 0 # type: ignore
        boosted_rate = n_rate * (1 + total_efficiency_bonus)
        if len(str(boosted_rate).split('.')[1]) > 4:
            boosted_rate = round(boosted_rate, 2)

        self.results_log['max_output'] = boosted_rate
        self.boosted_rate = boosted_rate
        return boosted_rate

    def calculate_total_extractors_needed(self) -> Dict[str, int]:
        extractors_needed = {}
        if self.boosted_rate <= 0:
            extractors_needed[self.recipe_name] = 0
        else:
            extractors_needed[self.recipe_name] = int(self.target_amount / self.boosted_rate) + (
                1 if self.target_amount % self.boosted_rate != 0 else 0
            )

        self.results_log['extractors_needed'] = extractors_needed
        return extractors_needed
