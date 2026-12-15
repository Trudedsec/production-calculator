from __future__ import annotations

import json
import shutil
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from Core.Data.modes import MODES, find_mode
from Core.Data.names import GAME_FOLDERS, shown_name
from Core.Data.power import OWN_POWER, POWER_SOURCES
from Core.errors import CalcError, NoUsableOption, log, require_number
from Core.Gui.TreeView import TreeView
from Core.Logic.Factory import Factory
from Core.Logic.Selector import Selector

PORT = 8765
SCRIPT = Path(__file__).with_name("mod.js")
INSTALLED = "mods/production-calculator.js"
TAG = f'<script src="/{INSTALLED}"></script>'
BACKUP = "index.html.before-mod"
SWITCHES = ("beacon", "parcel", "link")


def game_folder() -> Path:
    found = next((folder for folder in GAME_FOLDERS if (folder / "index.html").is_file()), None)
    if found is None:
        raise NoUsableOption("Incremental Factory isn't installed in any of these folders: "
                             + ", ".join(str(folder) for folder in GAME_FOLDERS))
    return found


# CODE_INTERACT: Puts the mod into the game, keeping the game's own start page next to it.
def install(game: Path | None = None) -> Path:
    game = game or game_folder()
    page = game / "index.html"
    if not (game / BACKUP).exists():
        shutil.copyfile(page, game / BACKUP)
    (game / INSTALLED).parent.mkdir(exist_ok=True)
    (game / INSTALLED).write_text(SCRIPT.read_text(encoding="utf-8").replace("/*PORT*/8765", str(PORT)), encoding="utf-8")
    text = page.read_bytes().decode("utf-8")
    if TAG not in text:
        page.write_bytes(text.replace("</body>", f"\t{TAG}\n\t</body>").encode("utf-8"))
    return game


# CODE_INTERACT: Takes the mod out and gives the game its own start page back.
def remove(game: Path | None = None) -> Path:
    game = game or game_folder()
    if (game / BACKUP).exists():
        shutil.move(game / BACKUP, game / "index.html")
    (game / INSTALLED).unlink(missing_ok=True)
    return game


# INFO: Answers the game: what can be built in a mode, and the 3 plans as the tree page.
class Bridge(BaseHTTPRequestHandler):
    factories: dict[tuple, Factory] = {}

    def do_OPTIONS(self):
        self._reply(204, b"", "text/plain")

    def do_GET(self):
        url = urlparse(self.path)
        ask = {key: values[-1] for key, values in parse_qs(url.query).items()}
        try:
            if url.path == "/choices":
                self._reply(200, json.dumps(self.Choices(ask.get("mode", ""))).encode(), "application/json")
            elif url.path == "/plan":
                self._reply(200, self.Plan(ask).encode(), "text/html; charset=utf-8")
            else:
                self._reply(404, b'{"error": "Nothing here."}', "application/json")
        except CalcError as error:
            self._reply(400, json.dumps({"error": str(error)}).encode(), "application/json")

    @staticmethod
    def Choices(mode: str) -> dict:
        switch = Selector(find_mode(mode).name)
        made = [item for item in switch.chain.production_chain if item not in switch.supply]
        return {
            "mode": switch.mode.name,
            "modes": list(MODES),
            "products": [{"id": item, "name": shown_name(item)} for item in made],
            "power": [*POWER_SOURCES[switch.mode.name], OWN_POWER],
            "switches": [part.name for part in switch.parts.values() if part.kind in SWITCHES and part.can],
        }

    @classmethod
    def Plan(cls, ask: dict[str, str]) -> str:
        off = tuple(sorted(name for name in ask.get("off", "").split(",") if name))
        key = find_mode(ask.get("mode", "")).name, ask.get("power", "coal"), off
        if key not in cls.factories:
            cls.factories[key] = Factory(Selector(key[0], off=off, power=key[1]))
        rate = require_number("Amount", ask.get("rate"), above=0)
        return TreeView(cls.factories[key].Projected(ask.get("product", ""), rate)).Page()

    def _reply(self, status: int, body: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Cross-Origin-Resource-Policy", "cross-origin")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        log.info("game asked %s", self.path)


def serve(port: int = PORT) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), Bridge)
    log.info("The calculator is listening for the game on port %s. Ctrl+C stops it.", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
