from __future__ import annotations

import json
import shutil
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

from Core.Data import (
    EMPIRE, INFINITE, OWN_POWER, POWER_SOURCES, game_folder, mode_from_game, progress, shown_name,
)
from Core.errors import TEMP, CalcError, InvalidInput, log, require_number, require_whole
from Core.Gui.AnalyzeView import AnalyzeView
from Core.Gui.ReachView import ReachView
from Core.Gui.TreeView import TreeView
from Core.Logic.Analyzer import FactoryPlan
from Core.Logic.Factory import Factory
from Core.Logic.Selector import Selector

PORT = 8765
SCRIPT = Path(__file__).with_name("mod.js")
INSTALLED = "mods/production-calculator.js"
TAG = f'<script src="/{INSTALLED}"></script>'
BACKUP = "index.html.before-mod"
SWITCHES = ("beacon", "parcel", "link")
GAME_MODES = {"macro": EMPIRE, "infinite": INFINITE, "custom": "Custom"}
LARGEST_PLAN = 32 * 1024 * 1024
LAST_PLAN = TEMP / "last_plan.json"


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


# INFO: Answers the game: what can be built in a mode, and the plans as the tree page.
class Bridge(BaseHTTPRequestHandler):
    factories: dict[tuple, Factory] = {}

    def do_OPTIONS(self):
        self._reply(204, b"", "text/plain")

    def do_GET(self):
        url = urlparse(self.path)
        ask = {key: values[-1] for key, values in parse_qs(url.query).items()}
        try:
            if url.path == "/choices":
                self._reply(200, json.dumps(self.Choices(ask)).encode(), "application/json")
            elif url.path == "/plan":
                self._reply(200, self.Plan(ask).encode(), "text/html; charset=utf-8")
            elif url.path == "/reach":
                self._reply(200, self.Reach(ask).encode(), "text/html; charset=utf-8")
            else:
                self._reply(404, b'{"error": "Nothing here."}', "application/json")
        except CalcError as error:
            self._reply(400, json.dumps({"error": str(error)}).encode(), "application/json")

    def do_POST(self):
        try:
            url = urlparse(self.path)
            if url.path not in ("/analyze", "/analyze/data"):
                self._reply(404, b'{"error": "Nothing here."}', "application/json")
                return
            size = int(self.headers.get("Content-Length") or 0)
            if not 0 < size <= LARGEST_PLAN:
                raise InvalidInput("The copy sent from the game is empty or too big.")
            ask = {key: values[-1] for key, values in parse_qs(url.query).items()}
            body = self.rfile.read(size)
            if url.path == "/analyze":
                self._reply(200, self.Analyze(body, ask).encode(), "text/html; charset=utf-8")
            else:
                self._reply(200, json.dumps(self.Rerun(body, ask)).encode(), "application/json")
        except CalcError as error:
            self._reply(400, json.dumps({"error": str(error)}).encode(), "application/json")

    # CODE_INTERACT: Reads a copy from the game with the panel's research, in the copy's own mode, and keeps it to look at again.
    @classmethod
    def Analyze(cls, body: bytes, ask: dict[str, str] | None = None) -> str:
        data = cls._read(body)
        plan = FactoryPlan(data)
        LAST_PLAN.parent.mkdir(parents=True, exist_ok=True)
        LAST_PLAN.write_text(json.dumps(data, indent=1), encoding="utf-8")
        switch, planner = cls._switches(plan, ask)
        query = urlencode(ask or {})
        return AnalyzeView(plan, switch, planner).Page(data, f"http://127.0.0.1:{PORT}", query)

    # INFO: The same copy again with the player's own inputs, for the page to show without a new paste.
    @classmethod
    def Rerun(cls, body: bytes, ask: dict[str, str] | None = None) -> dict:
        sent = cls._read(body)
        if not isinstance(sent, dict):
            raise InvalidInput("The page sent something that isn't a copy.")
        plan = FactoryPlan(sent.get("copy"))
        switch, planner = cls._switches(plan, ask)
        return AnalyzeView(plan, switch, planner, sent.get("inputs") or {}).Data()

    @staticmethod
    def _read(body: bytes):
        try:
            return json.loads(body)
        except (ValueError, UnicodeDecodeError) as error:
            raise InvalidInput("The copy sent from the game isn't readable.") from error

    @classmethod
    def _switches(cls, plan: FactoryPlan, ask: dict[str, str] | None) -> tuple[Selector, Selector]:
        ask = dict(ask or {})
        if ask.get("mode") != "custom":
            ask["mode"] = plan.mode
        return cls._switch(ask)[0], cls._switch({**ask, "power": OWN_POWER})[0]

    # CODE_INTERACT: What can be built with this save's research, so players don't have to check.
    @classmethod
    def Choices(cls, ask: dict[str, str]) -> dict:
        switch, synced = cls._switch({**ask, "power": "coal", "tiers": ""})
        made = [item for item in switch.chain.production_chain if item not in switch.supply]
        return {
            "mode": switch.mode.name,
            "modes": [{"id": game_id, "name": name} for game_id, name in GAME_MODES.items()],
            "products": [
                {"id": item, "name": shown_name(item), "needs": next(iter(switch.missing(item).values()), "")}
                for item in made
            ],
            "items": [
                {"id": item, "name": shown_name(item), "raw": item in switch.supply}
                for item in sorted(switch.chain.production_chain, key=shown_name)
            ],
            "power": [*(name for name in POWER_SOURCES[switch.mode.name] if switch.will(f"{name}_power")), OWN_POWER],
            "switches": [part.name for part in switch.parts.values() if part.kind in SWITCHES and part.can],
            "tiers": {name: tier for name, tier in switch.tiers.items() if name != "supply"},
            "synced": synced,
        }

    @classmethod
    def Plan(cls, ask: dict[str, str]) -> str:
        key = tuple(sorted((name, value) for name, value in ask.items() if name not in ("product", "rate")))
        if key not in cls.factories:
            cls.factories[key] = Factory(cls._switch(ask)[0])
        rate = require_number("Amount", ask.get("rate"), above=0)
        return TreeView(cls.factories[key].Projected(ask.get("product", ""), rate)).Page()

    # INFO: The page for a rate you have: everything it can feed, or, with a product, whether it makes that much.
    @classmethod
    def Reach(cls, ask: dict[str, str]) -> str:
        have = require_number("Rate you have", ask.get("have"), above=0)
        product = ask.get("product") or None
        want = require_number("Rate you want", ask.get("rate"), above=0) if product else None
        return ReachView(cls._switch(ask)[0], ask.get("item", ""), have, product, want).Page()

    # SPECIAL_CASE: Custom has every research and lets each tier dial go anywhere up to the game's top.
    @staticmethod
    def _switch(ask: dict[str, str]) -> tuple[Selector, dict]:
        custom = ask.get("mode") == "custom"
        mode = mode_from_game(ask.get("mode", ""), ask.get("base", "macro")).name
        research: list[str] | None = None
        tiers: dict[str, int] = {}
        unknown: list[str] = []
        if "research" in ask and not custom:
            research, tiers, unknown = progress(filter(None, ask["research"].split(",")), mode)
        if custom:
            tiers = Bridge._pairs(ask.get("tiers", ""))
        switch = Selector(
            mode, research,
            off=tuple(sorted(filter(None, ask.get("off", "").split(",")))),
            tiers=tiers, power=ask.get("power", "coal"),
            headroom=require_number("Headroom", ask.get("headroom", 5), minimum=0) / 100,
        )
        return switch, {"research": None if research is None else len(research), "unknown": unknown}

    @staticmethod
    def _pairs(text: str) -> dict[str, int]:
        pairs = {}
        for pair in filter(None, text.split(",")):
            name, _, value = pair.partition(":")
            pairs[name] = require_whole(f"Tier of '{name}'", value)
        return pairs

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
