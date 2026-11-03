# INFO: MAIN IMPORTS FOR THE MODULE
import sys as goongabonga
import os as meetables
import pandas as pd
import math
import asyncio
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
import xml.etree.ElementTree as ET

# INFO: PROJECT UTILITIES IMPORTS
goongabonga.path.append(meetables.path.abspath(meetables.path.join(meetables.path.dirname(__file__), '..', '..')))
from root.data.recipes import Production_Chain, EXTRACTED_RESOURCES
from root.data.upgrades import TechUpgrades
from root.data.beacons import BeaconSettings

class Data_Logger:
    @staticmethod
    def _append_text(Cache_F: str, text: str):
        with open(Cache_F, 'a', encoding='utf-8') as Cache_File:
            Cache_File.write(text)

    @staticmethod
    async def log_to_cache(Cache_F: str, messages: List[str], level: str = "INFO"):
        text = f"\n[{level}] Summary:\n" + ''.join(f"{message}\n" for message in messages) + "\n"
        await asyncio.to_thread(Data_Logger._append_text, Cache_F, text)

    @staticmethod
    async def log_table_to_cache(Cache_F: str, table_data: Dict[str, list], table_name: str = ""):
        df = pd.DataFrame(table_data)
        text = f"\n[INFO] {table_name} Table:\n{df.to_string(index=False)}\n\n"
        await asyncio.to_thread(Data_Logger._append_text, Cache_F, text)

# Set up initial data structures
tree = ET.parse(r'root\data\dataIndex.xml')
root = tree.getroot()

tiers = ['Tier_1', 'Tier_2', 'Tier_3']
dataframes = {}

def Text_EXCT(element, default=0.0):
    try:
        return float(element.text) if element is not None and element.text else default
    except ValueError:
        return default

class SlotManagement:
    TOTAL_SLOTS = 32
    MAX_CONNECTIONS = 8
    MIN_CONNECTIONS = 3

    connection_ranges = [
        (0, 2, 8),
        (3, 8, 7),
        (9, 14, 6),
        (15, 20, 5),
        (21, 26, 4),
        (27, 32, 3)
    ]

    def Con_Req(self, recipe: Dict[str, float]) -> int:
        if recipe.get('name') in EXTRACTED_RESOURCES:
            if 'coal' not in recipe:
                return 0

        input_count = len([key for key in recipe if key != 'output'])
        connection_limit = 3 if input_count < self.MIN_CONNECTIONS else input_count + 1
        return connection_limit

@dataclass
class BeaconSettings:
    efficiency_bonus: float
    tier: str
    producer_beacon_quantity: int
    extractor_beacon_quantity: int = 0

# Load data into dataframes from XML
for tier in tiers:
    sheet_element = root.find(tier)
    if sheet_element is not None:
        data = []
        for table in sheet_element.findall('DataTable'):
            entry = {
                'Producer_Slots': int(Text_EXCT(table.find('Producer_Slots'), 0)),
                'Beacon_Slots': int(Text_EXCT(table.find('Beacon_Slots'), 0)),
                'Beacon_Tier_Boost_2': Text_EXCT(table.find('Beacon_Tier_Boost__2')),
                'Beacon_Tier_Boost_4': Text_EXCT(table.find('Beacon_Tier_Boost__4')),
                'Beacon_Tier_Boost_8': Text_EXCT(table.find('Beacon_Tier_Boost__8')),
                'Beacon_Boost': Text_EXCT(table.find('Beacon_Boost')),
                'Production_Boost': Text_EXCT(table.find('Production_Boost')),
                'Used_Slots': int(Text_EXCT(table.find('used_slots_'), 0)),
                'Set_Connection': int(Text_EXCT(table.find('SET_CONNECTION_'), 0)),
                'Filter_Gate_Percentage': Text_EXCT(table.find('Filter_Gate'))
            }
            data.append(entry)
        if data:
            df = pd.DataFrame(data)
            dataframes[tier] = df

class Producer:
    def __init__(self, recipe_name: str, target_amount: float, production_chain: Production_Chain,
                 beacons_instance: Optional[BeaconSettings] = None, upgrades: TechUpgrades = None):
        self.recipe_name = recipe_name
        self.target_amount = target_amount
        self.production_chain = production_chain
        self.beacons = beacons_instance
        self.upgrades = upgrades
        self.recipe = self.production_chain.get_recipe(recipe_name)
        self.connection_limit = SlotManagement().Con_Req(self.recipe)
        self.Opt_Log = []
        temp_dir = meetables.path.join(meetables.path.dirname(__file__), '..', 'resources', 'Temp')
        if not meetables.path.exists(temp_dir):
            meetables.makedirs(temp_dir)
        self.Cache_F = meetables.path.join(temp_dir, f"{recipe_name}_cache.txt")

        if self.beacons and not hasattr(self.beacons, 'extractor_beacon_quantity'):
            self.beacons.extractor_beacon_quantity = 0

    async def ConFig(self) -> List['ProducerParcel']:

        # Check if the recipe is an extracted resource
        if self.recipe_name in EXTRACTED_RESOURCES:
            return []


        beacon_tier = f"Tier_{self.beacons.tier.split()[-1]}" if isinstance(self.beacons.tier, str) else self.beacons.tier.value.replace(" ", "_")
        if beacon_tier in dataframes:
            data = dataframes[beacon_tier]


            # Step 1: Filter by Set_Connection
            Filter_G = data[data['Set_Connection'] == self.connection_limit]
            if Filter_G.empty:
                self.Opt_Log.append("[WARNING] No valid configurations found after `Set_Connection` filter.")
                await Data_Logger.log_to_cache(self.Cache_F, self.Opt_Log)
                return []


            # Step 2: Filter for Beacon_Slots >= 1
            Filter_G_with_beacons = Filter_G[Filter_G['Beacon_Slots'] >= 1]
            if not Filter_G_with_beacons.empty:
                Filter_G = Filter_G_with_beacons


            # Step 3: Filter top 25% by Production_Boost
            threshold = Filter_G['Production_Boost'].quantile(0.75)
            top_25_data = Filter_G[Filter_G['Production_Boost'] >= threshold].sort_values(by='Production_Boost', ascending=False)
            if top_25_data.empty:
                self.Opt_Log.append("[WARNING] No valid configurations found after the top 25% filter.")
                await Data_Logger.log_to_cache(self.Cache_F, self.Opt_Log)
                return []


            # Step 4: Filter data for highest Beacon_Slots > 1
            highest_beacon_data = top_25_data[top_25_data['Beacon_Slots'] > 1]
            if not highest_beacon_data.empty:
                top_25_data = highest_beacon_data


            # Step 5: Filter data for highest Beacon_Tier_Boost
            if not top_25_data.empty:
                # Identify and keep only the relevant beacon tier boost column
                boost_column = f"Beacon_Tier_Boost_{int(self.beacons.efficiency_bonus * 100)}"
                columns_to_keep = ['Producer_Slots', 'Beacon_Slots', boost_column, 'Beacon_Boost',
                                   'Production_Boost', 'Used_Slots', 'Set_Connection']

                # Filter the final DataFrame with relevant columns
                final_data = top_25_data[columns_to_keep].copy()
                #TODO: removed for testing final_data = final_data.rename(columns={boost_column: 'Selected_Beacon_Boost'})

                # Add 'Parcels Needed' column before the final filter
                final_data['Parcels Needed'] = (self.target_amount / final_data['Production_Boost']).apply(
                    lambda x: int(x) + (1 if x % 1 != 0 else 0)
                )

                # Sort data for final output
                final_data_sorted = final_data.sort_values(by=['Producer_Slots', 'Production_Boost'], ascending=[True, False])

                # Log the final table to cache with recipe name as the title
                await Data_Logger.log_table_to_cache(self.Cache_F, final_data_sorted.to_dict('list'), self.recipe_name)

                # Apply Final_Filter to find the best configuration
                final_config = ProducerParcel.Final_Filter(final_data_sorted)
                if final_config:
                    final_config_message = f"Best Configuration with Highest Beacon Count and Lowest Parcels Needed: {final_config}"
                    await Data_Logger.log_to_cache(self.Cache_F, [final_config_message])
                    return final_config

                # Create ProducerParcel instances
                producer_parcels = []
                for index, row in final_data_sorted.iterrows():
                    try:
                        parcel = ProducerParcel(
                            target_amount=self.target_amount,
                            optimized_slots=(row['Producer_Slots'], row['Beacon_Slots']),
                            Production_Boost=row['Production_Boost'],
                            beacon_tier_boost=self.beacons.efficiency_bonus,
                            beacon_settings=self.beacons
                        )
                        producer_parcels.append(parcel)
                    except Exception as e:
                        self.Opt_Log.append(f"Error creating ProducerParcel from row index {index}: {e}")

                return producer_parcels if producer_parcels else []

            else:
                self.Opt_Log.append("[WARNING] No valid data after final filtering.")
                await Data_Logger.log_to_cache(self.Cache_F, self.Opt_Log)
                return []


class ProducerParcel:
    def __init__(self, target_amount: float, optimized_slots: Tuple[int, int], Production_Boost: float, beacon_tier_boost: float, beacon_settings: BeaconSettings):
        self.target_amount = target_amount
        self.producer_slots, self.beacon_slots = optimized_slots
        self.Production_Boost = Production_Boost
        self.beacon_settings = beacon_settings
        self.beacon_tier_boost = beacon_tier_boost
        self.boosted_rate = self.Calc_Boost()
        self.matching_boost = self.compare_boosts()
        self.parcels_needed = self.calculate_parcels_needed()


    def Calc_Boost(self) -> float:
        production_bonus = 1 + (self.beacon_slots * self.beacon_settings.efficiency_bonus)
        boosted_rate = round(self.producer_slots * production_bonus, 2)
        return boosted_rate


    def compare_boosts(self) -> bool:
        return self.Production_Boost == self.boosted_rate


    def calculate_parcels_needed(self) -> int:
        parcels_needed = self.target_amount / self.boosted_rate
        return int(parcels_needed) + (1 if parcels_needed % 1 != 0 else 0)


    def get_parcel_summary(self) -> dict:
        return {
            "Target Amount": self.target_amount,
            "Producer Slots": self.producer_slots,
            "Beacon Slots": self.beacon_slots,
            "Boosted Rate per Parcel": self.boosted_rate,
            "Production Boost (Provided)": self.Production_Boost,
            "Boost Match": self.matching_boost,
            "parcels_needed": self.parcels_needed,
        }

    @staticmethod
    def Final_Filter(data: pd.DataFrame):


        # Step 1: Find the minimum 'Parcels Needed'
        min_parcels_needed = data['Parcels Needed'].min()
        lowest_parcel_data = data[data['Parcels Needed'] == min_parcels_needed]
        if lowest_parcel_data.empty:
            return None

        # Step 2: find the one with the highest 'Beacon_Slots'
        highest_beacon_config = lowest_parcel_data.loc[lowest_parcel_data['Beacon_Slots'].idxmax()]
        return highest_beacon_config.to_dict()
