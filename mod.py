import sys

from Core.errors import run
from Core.Gui.Bridge import install, remove, serve


# INFO: Puts the calculator into the game and answers it, or takes it out again with "remove".
def main():
    if sys.argv[1:] == ["remove"]:
        print(f"The game is back to how it was: {remove()}")
        return
    print(f"The calculator is in the game: {install()}")
    print("Start Incremental Factory from Steam and press the Calculator button. Keep this window open.")
    serve()


if __name__ == "__main__":
    sys.exit(run(main))
