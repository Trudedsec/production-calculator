import numpy as np
import matplotlib.pyplot as plt

# Constants
STEEL_OUTPUT_PER_FACTORY = [10, 14, 18]  # Possible outputs per factory setup
IRON_PLATES_PER_STEEL = [30, 35, 40]  # Corresponding iron plates needed
IRON_PLATE_OUTPUT_PER_FACTORY = 32.48
IRON_ORE_PER_IRON_PLATE = 2
MINERS_PER_EXTRACTOR = 14
IRON_ORE_OUTPUT_PER_MINER = 1.2
BEACONS_PER_EXTRACTOR = 2
# Constants for mining calculations
MINERS_PER_EXTRACTOR = 16  # Example value, adjust as necessary
BEACONS_PER_EXTRACTOR = 2  # Example value, adjust as necessary
IRON_ORE_OUTPUT_PER_MINER = 1.2  # Base output per miner, define this based on your application needs
BEACON_BOOST = 0.08  # Boost per beacon, adjust as necessary

BEACON_BOOST = 0.04
BASE_ENERGY_COST = 0.69

def simulate_scenarios(steel_target, scenarios):
    results = []
    for i, output in enumerate(STEEL_OUTPUT_PER_FACTORY):
        num_steel_factories = np.ceil(steel_target / output)
        iron_needed = num_steel_factories * IRON_PLATES_PER_STEEL[i]
        num_iron_plate_factories = np.ceil(iron_needed / IRON_PLATE_OUTPUT_PER_FACTORY)
        iron_ore_needed = iron_needed * IRON_ORE_PER_IRON_PLATE
        iron_ore_output = MINERS_PER_EXTRACTOR * IRON_ORE_OUTPUT_PER_MINER * (1 + BEACONS_PER_EXTRACTOR * BEACON_BOOST)
        num_iron_mines = np.ceil(iron_ore_needed / iron_ore_output)
        energy_cost = num_iron_mines * BASE_ENERGY_COST * (1 + scenarios[i]['energy_multiplier'])
        results.append((num_steel_factories, num_iron_plate_factories, num_iron_mines, energy_cost))
    
    return results

def plot_results(results):
    labels = ['Low Demand', 'Medium Demand', 'High Demand']
    steel_factories, iron_factories, iron_mines, energy_costs = zip(*results)
    
    x = np.arange(len(labels))
    width = 0.35

    fig, ax = plt.subplots()
    rects1 = ax.bar(x - width/2, steel_factories, width, label='Steel Factories')
    rects2 = ax.bar(x + width/2, iron_factories, width, label='Iron Plate Factories')

    ax.set_xlabel('Scenarios')
    ax.set_title('Factory Requirements by Scenario')
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.legend()

    plt.show()

def main():
    steel_target = 10000
    scenarios = [{'energy_multiplier': 1.0}, {'energy_multiplier': 1.1}, {'energy_multiplier': 1.2}]
    results = simulate_scenarios(steel_target, scenarios)
    plot_results(results)

if __name__ == "__main__":
    main()
