import numpy as np
import pandas as pd

# Constants
IRON_PLATE_OUTPUT_PER_FACTORY = 32.48  # Output per iron plate factory
IRON_ORE_PER_IRON_PLATE = 2  # Ore required per iron plate
IRON_ORE_OUTPUT_PER_MINER = 1.2  # Base output per miner
SPEED_BEACON_BOOST = 0.08  # Speed boost per speed beacon
PRODUCTION_BEACON_BOOST = 0.04  # Production boost per production beacon
BASE_ENERGY_COST = 0.69

# Parameters for brute-force search
MIN_MINERS_PER_EXTRACTOR = 8
MAX_MINERS_PER_EXTRACTOR = 16
MIN_SPEED_BEACONS = 0
MAX_SPEED_BEACONS = 5
MIN_PRODUCTION_BEACONS_IRON = 0
MAX_PRODUCTION_BEACONS_IRON = 10
MIN_PRODUCTION_BEACONS_STEEL = 0
MAX_PRODUCTION_BEACONS_STEEL = 10

# Target steel production
STEEL_TARGET = 10000

def simulate_parcels(miners_per_extractor, speed_beacons, iron_producer_beacons, steel_producer_beacons):
    parcels_needed = 0
    steel_crafters = 32 - steel_producer_beacons
    iron_crafters = 32 - iron_producer_beacons

    # Steel production calculation
    steel_per_factory = steel_crafters * (1 + steel_producer_beacons * PRODUCTION_BEACON_BOOST)
    num_steel_factories = np.ceil(STEEL_TARGET / steel_per_factory)
    
    # Iron plate production calculation
    iron_needed = num_steel_factories * 35  # Assume 35 iron plates per steel factory
    num_iron_plate_factories = np.ceil(iron_needed / IRON_PLATE_OUTPUT_PER_FACTORY)
    
    # Iron ore extraction calculation
    iron_ore_needed = iron_needed * IRON_ORE_PER_IRON_PLATE
    iron_ore_output = miners_per_extractor * IRON_ORE_OUTPUT_PER_MINER * (1 + speed_beacons * SPEED_BEACON_BOOST)
    num_iron_mines = np.ceil(iron_ore_needed / iron_ore_output)
    
    # Total parcels are the sum of steel factories, iron plate factories, and iron mines
    parcels_needed = num_steel_factories + num_iron_plate_factories + num_iron_mines
    
    return parcels_needed

def brute_force_search():
    best_combination = None
    min_parcels = float('inf')

    # Loop over all possible combinations
    for miners_per_extractor in range(MIN_MINERS_PER_EXTRACTOR, MAX_MINERS_PER_EXTRACTOR + 1):
        for speed_beacons in range(MIN_SPEED_BEACONS, MAX_SPEED_BEACONS + 1):
            for iron_producer_beacons in range(MIN_PRODUCTION_BEACONS_IRON, MAX_PRODUCTION_BEACONS_IRON + 1):
                for steel_producer_beacons in range(MIN_PRODUCTION_BEACONS_STEEL, MAX_PRODUCTION_BEACONS_STEEL + 1):
                    # Simulate for the current combination of parameters
                    parcels = simulate_parcels(miners_per_extractor, speed_beacons, iron_producer_beacons, steel_producer_beacons)
                    
                    # If this is the best (smallest) number of parcels, store the combination
                    if parcels < min_parcels:
                        min_parcels = parcels
                        best_combination = {
                            "Miners per Extractor": miners_per_extractor,
                            "Speed Beacons per Extractor": speed_beacons,
                            "Iron Producer Beacons": iron_producer_beacons,
                            "Steel Producer Beacons": steel_producer_beacons,
                            "Parcels Needed": parcels
                        }

    return best_combination

def main():
    best_combination = brute_force_search()
    
    # Print out the best combination found
    print("\nBest Configuration to Produce 10,000 Steel with Minimum Parcels:")
    for key, value in best_combination.items():
        print(f"{key}: {value}")

if __name__ == "__main__":
    main()
