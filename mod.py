import ctypes
import socket
import subprocess
import sys
import threading

from Core.errors import log, run
from Core.Gui.Bridge import PORT, Bridge, follow_parent, install, remove, serve
from Core.Gui.Updater import GAME_VERSION, TAKE_OVER, VERSION


# INFO: Installs the calculator into the game and runs its server; "remove" uninstalls it.
def main():
    if sys.argv[1:] == ["remove"]:
        log.info("The game is back to how it was: %s", remove())
        return
    welcome(sys.argv[1:] == [TAKE_OVER])
    Bridge.updater.Clean()
    log.info("Put the panel in the game: %s", install())
    if sys.argv[1:] == [TAKE_OVER]:
        threading.Thread(target=follow_parent, daemon=True).start()
        serve()
        return
    if sys.argv[1:]:
        play(sys.argv[1:])
        return
    log.info("Start Incremental Factory from Steam and press the Calculator button.")
    serve()


# INFO: The top of the calculator's window: which version runs, and what it does and doesn't do.
def welcome(updated: bool) -> None:
    title = f"Production Calculator {VERSION}"
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetConsoleTitleW(title)
    line = "-" * 78
    print(
        f"\n{line}\n  {title}{'  (just updated)' if updated else ''}\n  Made for Incremental Factory {GAME_VERSION}\n\n"
        "  This window does the calculator's work and shows what it's doing.\n"
        "  Keep it open while you play.\n\n"
        f"  It only talks to the game on this computer (127.0.0.1:{PORT}), and to\n"
        "  GitHub to look for new versions. Your save and your plans are never sent.\n"
        f"{line}\n", flush=True,
    )


# CODE_INTERACT: Started from Steam's launch options with the game's command, so the calculator closes with the game.
def play(game: list[str]) -> None:
    with socket.socket() as probe:
        running = probe.connect_ex(("127.0.0.1", PORT)) == 0
    if running:
        log.info("The calculator is already running in another window, so the game will use that one.")
    else:
        threading.Thread(target=serve, args=(PORT,), daemon=True).start()
    log.info("Starting the game. This window closes when you quit it.")
    subprocess.run(game)


if __name__ == "__main__":
    sys.exit(run(main))
