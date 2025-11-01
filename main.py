import sys,os
from Core.Logic.RecipeBreakDown import BreakdownManager
from Core.Data.recipes import Production_Chain
import logging
production_chain = Production_Chain()
breakdown_manager = BreakdownManager(production_chain)


def get_user_input_recipe():
    """
    Function to get user input for a product and amount.
    """
    product = input("Enter the product name for breakdown analysis: ").strip()
    try:
        amount = float(input(f"Enter the amount of '{product}' you want to produce: ").strip())
    except ValueError:
        logging.error("Invalid amount. Please enter a valid number.")
        return None, None
    return product, amount

def test_BrkDwn_Raw(product, amount):
    logging.info(f"Testing raw material breakdown for '{product}' with amount {amount}...")
    df_raw = breakdown_manager.get_BrkDwn_Raw(product, amount)
    if df_raw.empty:
        logging.warning(f"No raw material breakdown data for '{product}'.")
    else:
        print("\nRaw Material Breakdown:")
        print(df_raw)

# Test function for producer material breakdown with user input
def test_BrkDwn_Comp_1(product, amount):
    logging.info(f"Testing producer material breakdown for '{product}' with amount {amount}...")
    df_producer = breakdown_manager.get_Prod_BrkDwn(product, amount)
    if df_producer.empty:
        logging.warning(f"No producer material breakdown data for '{product}'.")
    else:
        print("\nProducer Material Breakdown:")
        print(df_producer)

if __name__ == "__main__":
    # Get user input
    product, amount = get_user_input_recipe()

    # Validate input and run tests if valid
    if product and amount:
        test_BrkDwn_Raw(product, amount)
        test_BrkDwn_Comp_1(product, amount)
    else:
        logging.error("Testing aborted due to invalid input.")

    Ingredient
