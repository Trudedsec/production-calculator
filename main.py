import sys
import webbrowser

from Core.Data.modes import MODES
from Core.Data.power import OWN_POWER, POWER_SOURCES
from Core.errors import CalcError, lookup, require_number, run
from Core.Gui.TreeView import TreeView
from Core.Logic.Factory import PRODUCT, RATE, Blueprint, Factory
from Core.Logic.Optimizer import GOALS
from Core.Logic.Selector import Selector


def get_user_input_recipe():
    product = input(f"Enter the product name for breakdown analysis [{PRODUCT}]: ").strip() or PRODUCT
    amount = input(f"Enter the amount of '{product}' you want to produce [{RATE:g}]: ").strip() or RATE
    return product, require_number("Amount", amount, above=0)


def choose(question, choices):
    listed = ", ".join(f"{number} = {name}" for number, name in enumerate(choices, 1))
    answer = input(f"{question} ({listed}) [1]: ").strip() or "1"
    if answer.isdigit() and 1 <= int(answer) <= len(choices):
        return choices[int(answer) - 1]
    return lookup({name.lower(): name for name in choices}, answer.lower(), "choice")


def get_user_switch():
    mode = choose("Mode", list(MODES))
    power = choose("Power", [*POWER_SOURCES[mode], OWN_POWER])
    off = input("Anything you don't want to use? Like speed_beacon, productivity_beacon [nothing]: ")
    return Selector(mode, off=[name.strip() for name in off.split(",") if name.strip()], power=power)


def open_tree(plans):
    path = TreeView(plans).Save()
    print(f"\nThe tree is saved in {path}")
    if choose("Open it in your browser?", ["yes", "no"]) == "yes" and not webbrowser.open(path.as_uri()):
        print("No browser opened. Open that file yourself.")


def show(blueprint: Blueprint):
    print("\nParcels\n" + blueprint.Parcels().to_string(index=False))
    print("\nRaw materials\n" + blueprint.Supply().to_string(index=False))
    print("\nNodes\n" + blueprint.Nodes().to_string(index=False))
    for note in blueprint.notes:
        print(f"\nNote: {note}")


def look_closer(blueprint: Blueprint):
    while item := input("\nLook closer at an item [done]: ").strip():
        try:
            print("\n" + blueprint.Options(item).to_string(index=False))
            print("\n" + blueprint.Links(item).to_string(index=False))
        except CalcError as error:
            print(error)


# INFO: Asks what you want to build, plans 3 factories for it and shows them.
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
