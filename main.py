import logging
import sys
import webbrowser

from Core.Data.modes import MODES
from Core.Data.power import POWER_SOURCES
from Core.Data.recipes import Production_Chain
from Core.errors import CalcError, lookup, require_number, run
from Core.Gui.TreeView import TreeView
from Core.Logic.Factory import PRODUCT, RATE, Blueprint, Factory
from Core.Logic.Optimizer import GOALS
from Core.Logic.RecipeBreakDown import BreakdownManager
from Core.Logic.Selector import OWN_POWER, Selector

production_chain = Production_Chain()
breakdown_manager = BreakdownManager(production_chain)


def get_user_input_recipe():
    product = input(f"Enter the product name for breakdown analysis [{PRODUCT}]: ").strip() or PRODUCT
    amount = input(f"Enter the amount of '{product}' you want to produce [{RATE:g}]: ").strip() or RATE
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

def choose(question, choices):
    """Pick one by its number or its name. Enter takes the first."""
    listed = ", ".join(f"{number} = {name}" for number, name in enumerate(choices, 1))
    answer = input(f"{question} ({listed}) [1]: ").strip() or "1"
    if answer.isdigit() and 1 <= int(answer) <= len(choices):
        return choices[int(answer) - 1]
    return lookup({name.lower(): name for name in choices}, answer.lower(), "choice")

def get_user_switch():
    """Which mode, what may not be used, and what the factory runs on."""
    mode = choose("Mode", list(MODES))
    power = choose("Power", [*POWER_SOURCES[mode], OWN_POWER])
    off = input("Anything you don't want to use? Like speed_beacon, productivity_beacon [nothing]: ")
    return Selector(mode, off=[name.strip() for name in off.split(",") if name.strip()], power=power)

def open_tree(plans):
    """The same plans as a tree you can click through, in your browser."""
    path = TreeView(plans).Save()
    print(f"\nThe tree is saved in {path}")
    if choose("Open it in your browser?", ["yes", "no"]) == "yes" and not webbrowser.open(path.as_uri()):
        print("No browser opened. Open that file yourself.")

def show(blueprint: Blueprint):
    print("\nParcels\n" + blueprint.Parcels().to_string(index=False))
    print("\nRaw materials\n" + blueprint.Supply().to_string(index=False))
    print("\nNodes\n" + blueprint.Nodes().to_string(index=False))
    for note in [*blueprint.layout.notes, *(problem.message for problem in blueprint.plan.problems)]:
        print(f"\nNote: {note}")

def look_closer(blueprint: Blueprint):
    """The other ways to make an item, and everything it is linked to."""
    while item := input("\nLook closer at an item [done]: ").strip():
        try:
            print("\n" + blueprint.Options(item).to_string(index=False))
            print("\n" + blueprint.Links(item).to_string(index=False))
        except CalcError as error:
            print(error)

def main():
    switch = get_user_switch()
    product, amount = get_user_input_recipe()
    factory = Factory(switch)

    print(f"\nPlanning and simulating {len(GOALS)} factories for {amount:,.10g} {product} per tick...")
    plans = factory.Projected(product, amount, done=lambda goal, plan: print(
        f"  {goal}: {plan.layout.total_parcels} parcels, {plan.run.output:.1f} per tick"))
    print(f"\n{factory.Compare(plans).to_string()}")
    for note in factory.Same(plans):
        print(f"\nNote: {note}")
    open_tree(plans)

    goal = choose("\nWhich one do you want to see", list(plans))
    show(plans[goal])
    look_closer(plans[goal])


if __name__ == "__main__":
    sys.exit(run(main))
