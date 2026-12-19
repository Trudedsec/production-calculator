import socket
import subprocess
import sys
import threading

from Core.errors import run
from Core.Gui.Bridge import PORT, install, remove, serve


# INFO: Puts the calculator into the game and answers it, or takes it out again with "remove".
def main():
    if sys.argv[1:] == ["remove"]:
        print(f"The game is back to how it was: {remove()}")
        return
    print(f"The calculator is in the game: {install()}")
    if sys.argv[1:]:
        play(sys.argv[1:])
        return
    print("Start Incremental Factory from Steam and press the Calculator button. Keep this window open.")
    serve()


# CODE_INTERACT: Steam's launch option hands over the game's own command, so the calculator stops when the game does.
def play(game: list[str]) -> None:
    with socket.socket() as probe:
        running = probe.connect_ex(("127.0.0.1", PORT)) == 0
    if running:
        print("The calculator is already running in another window, so the game will use that one.")
    else:
        threading.Thread(target=serve, args=(PORT,), daemon=True).start()
    print("Starting the game. This window closes when you quit it.")
    subprocess.run(game)


if __name__ == "__main__":
    sys.exit(run(main))
