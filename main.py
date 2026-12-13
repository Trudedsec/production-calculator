import logging
import sys

from Core.Data.recipes import Production_Chain
from Core.errors import require_number, run
from Core.Logic import Extraction
from Core.Logic.RecipeBreakDown import BreakdownManager

production_chain = Production_Chain()
breakdown_manager = BreakdownManager(production_chain)


def get_user_input_recipe():
    product = input("Enter the product name for breakdown analysis: ").strip()
    amount = input(f"Enter the amount of '{product}' you want to produce: ").strip()
    return product, require_number("Amount", amount, above=0)

def test_BrkDwn_Raw(product, amount):
    logging.info(f"Testing raw material breakdown for '{product}' with amount {amount}...")
    df_raw = breakdown_manager.get_BrkDwn_Raw(product, amount)
    if df_raw.empty:
        logging.warning(f"No raw material breakdown data for '{product}'.")
    else:
        print("\nRaw Material Breakdown:")
        print(df_raw)

def test_BrkDwn_Comp_1(product, amount):
    logging.info(f"Testing producer material breakdown for '{product}' with amount {amount}...")
    df_producer = breakdown_manager.get_Prod_BrkDwn(product, amount)
    if df_producer.empty:
        logging.warning(f"No producer material breakdown data for '{product}'.")
    else:
        print("\nProducer Material Breakdown:")
        print(df_producer)

def main():
    config = {
    "df_raw": [("copper_ore", 3200)],
    "min_yield": 0.5,
    "initial_R": "copper_ore",
    "initial_Qty": 1,
    "Initial_Ext_Bec_Qty": 2,
    "ext_tier": 4.5,
    "ext_eff_bonus": 0.08,
}

    extractor = Extraction.Extractor(config)

    for b in range(1, 16):
        print(f"\n[{b} Beacon(s)]")

        max_used = extractor.building_SL - b
        if max_used <= 0:
            continue

        for used in range(1, max_used + 1):
            rate = extractor.Rate(used_slots=used, Bec_Qty=b)
            test = extractor.Engine(user_Rate=rate)
            print(f"testing {test}")


if __name__ == "__main__":
    sys.exit(run(main))
