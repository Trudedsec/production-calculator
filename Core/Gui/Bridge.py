from __future__ import annotations

import json
import os
import shutil
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

from Core.Data import (
    EMPIRE, INFINITE, OWN_POWER, POWER_SOURCES, game_folder, icon_file, in_order, item_group,
    mode_from_game, progress, shown_name,
)
from Core.errors import TEMP, CalcError, InvalidInput, require_number, require_whole
from Core.errors import log as main_log
from Core.Gui.AnalyzeView import AnalyzeView
from Core.Gui.ReachView import ReachView
from Core.Gui.TreeView import TreeView
from Core.Gui.Updater import VERSION, Updater
from Core.Logic.Analyzer import FactoryPlan
from Core.Logic.Factory import MOST_OUTPUT, Blueprint, Factory
from Core.Logic.Optimizer import GOALS
from Core.Logic.Selector import Selector
from Core.Logic.Unlocks import Unlocks

PORT = 8765
SCRIPT = Path(__file__).with_name("mod.js")
INSTALLED = "mods/production-calculator.js"
TAG = f'<script src="/{INSTALLED}"></script>'
BACKUP = "index.html.before-mod"
SWITCHES = ("beacon", "parcel", "link")
GAME_MODES = {"macro": EMPIRE, "infinite": INFINITE, "custom": "Custom"}
COMPARE = "Compare plans"
RESEARCH_TIPS = "Research that helps"
STEPS = (*GOALS, COMPARE, MOST_OUTPUT, RESEARCH_TIPS)
LARGEST_PLAN = 32 * 1024 * 1024
LAST_PLAN = TEMP / "last_plan.json"
VERSION_SPOT = "/*VERSION*/''"

log, plans_log, game_log = main_log, main_log.getChild("plan"), main_log.getChild("game")


# CODE_INTERACT: Installs the mod and keeps a copy of the game's start page.
def install(game: Path | None = None) -> Path:
    game = game or game_folder()
    page = game / "index.html"
    if not (game / BACKUP).exists():
        shutil.copyfile(page, game / BACKUP)
    (game / INSTALLED).parent.mkdir(exist_ok=True)
    (game / INSTALLED).write_text(SCRIPT.read_text(encoding="utf-8").replace("/*PORT*/8765", str(PORT)).replace(VERSION_SPOT, f"'{VERSION}'"), encoding="utf-8")
    text = page.read_bytes().decode("utf-8")
    if TAG not in text:
        page.write_bytes(text.replace("</body>", f"\t{TAG}\n\t</body>").encode("utf-8"))
    return game


# CODE_INTERACT: Removes the mod and restores the game's start page.
def remove(game: Path | None = None) -> Path:
    game = game or game_folder()
    if (game / BACKUP).exists():
        shutil.move(game / BACKUP, game / "index.html")
    (game / INSTALLED).unlink(missing_ok=True)
    return game


# INFO: The local server the in-game panel talks to.
class Bridge(BaseHTTPRequestHandler):
    factories: dict[tuple, Factory] = {}
    jobs: dict[str, list[str]] = {}
    stopped: set[str] = set()
    updater = Updater()
    updating = False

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
            elif url.path in ("/progress", "/stop"):
                self._reply(200, json.dumps(self.Progress(ask.get("job", ""), url.path == "/stop")).encode(), "application/json")
            elif url.path == "/version":
                self._reply(200, json.dumps({"version": VERSION}).encode(), "application/json")
            elif url.path == "/update":
                self._reply(200, json.dumps(self.updater.News("now" in ask)).encode(), "application/json")
            elif url.path == "/update/status":
                self._reply(200, json.dumps(self.updater.Status()).encode(), "application/json")
            elif url.path == "/reach":
                self._reply(200, self.Reach(ask).encode(), "text/html; charset=utf-8")
            else:
                self._reply(404, b'{"error": "Nothing here."}', "application/json")
        except CalcError as error:
            game_log.info("Told the panel: %s", error)
            self._reply(400, json.dumps({"error": str(error)}).encode(), "application/json")

    def do_POST(self):
        try:
            url = urlparse(self.path)
            if url.path in ("/update/download", "/update/install"):
                self.Update(url.path == "/update/install")
                return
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
            game_log.info("Told the panel: %s", error)
            self._reply(400, json.dumps({"error": str(error)}).encode(), "application/json")

    # CODE_INTERACT: Downloads the new version, or stops this server so the new version can take over; web pages may not ask for it.
    def Update(self, install: bool) -> None:
        if self.headers.get("Origin", "").startswith("http"):
            raise InvalidInput("Only the game can update the calculator.")
        self.updater.Download()
        self._reply(200, b"{}", "application/json")
        if install:
            log.info("Version %s stops listening, so the new one can start.", VERSION)
            Bridge.updating = True
            threading.Thread(target=self.server.shutdown, daemon=True).start()

    # CODE_INTERACT: Analyzes a pasted copy in its own mode with the panel's research, and saves it as the last plan.
    @classmethod
    def Analyze(cls, body: bytes, ask: dict[str, str] | None = None) -> str:
        data = cls._read(body)
        plan = FactoryPlan(data)
        game_log.info("Analyzing the parcels you copied")
        LAST_PLAN.parent.mkdir(parents=True, exist_ok=True)
        LAST_PLAN.write_text(json.dumps(data, indent=1), encoding="utf-8")
        switch, planner = cls._switches(plan, ask)
        query = urlencode(ask or {})
        return AnalyzeView(plan, switch, planner).Page(data, f"http://127.0.0.1:{PORT}", query)

    # INFO: Runs the same copy again with the inputs typed on the page.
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

    # CODE_INTERACT: What the save's research can build.
    @classmethod
    def Choices(cls, ask: dict[str, str]) -> dict:
        switch, synced = cls._switch({**ask, "power": "coal", "tiers": ""})
        game_log.info(
            "The panel is open: %s, %s", switch.mode.name,
            "every research" if synced["research"] is None else f"{synced['research']} research read from your save",
        )
        items = [
            {"id": item, "name": shown_name(item), "group": item_group(item), "icon": icon_file(item), "raw": item in switch.supply,
             "needs": "" if item in switch.supply else next(iter(switch.missing(item).values()), "")}
            for item in in_order(switch.chain.production_chain)
        ]
        return {
            "mode": switch.mode.name,
            "modes": [{"id": game_id, "name": name} for game_id, name in GAME_MODES.items()],
            "products": [item for item in items if not item["raw"]],
            "items": items,
            "power": [*(name for name in POWER_SOURCES[switch.mode.name] if switch.will(f"{name}_power")), OWN_POWER],
            "kinds": {part.name: part.kind for part in switch.parts.values() if part.kind in SWITCHES},
            "switches": [part.name for part in switch.parts.values() if part.kind in SWITCHES and part.can],
            "tiers": {name: tier for name, tier in switch.tiers.items() if name != "supply"},
            "synced": synced,
        }

    @classmethod
    def Plan(cls, ask: dict[str, str]) -> str:
        product = ask.get("product", "")
        asked = require_number("Amount", ask.get("rate"), above=0)
        switch = cls._switch(ask)[0]
        # INFO: A product that isn't researched yet is planned as if it were, and the page says what it needs.
        ahead = switch.Ahead(product)
        key = tuple(ahead), *sorted((name, value) for name, value in ask.items() if name not in ("product", "rate", "job"))
        if key not in cls.factories:
            cls.factories[key] = Factory(switch.With(ahead) if ahead else switch)
        factory, job = cls.factories[key], ask.get("job", "")
        done = cls.jobs[job] = []

        began = time.monotonic()
        plans_log.info("%s %s per tick, %s, power: %s", f"{asked:,.10g}", shown_name(product), switch.mode.name, switch.power)
        if ahead:
            plans_log.info("  Not researched yet, so planned as if it were: %s", ", ".join(ahead))

        def step(name: str, *built: Blueprint) -> None:
            if job in cls.stopped:
                raise InvalidInput("Stopped.")
            if name not in done:
                done.append(name)
                found = "".join(f": {one.layout.total_parcels:,} parcels and nodes, {one.run.output:,.1f}/t in {one.run.ticks:,} simulated ticks" for one in built)
                plans_log.info("  %5.1f s  %s%s", time.monotonic() - began, name, found)

        try:
            plans = factory.Projected(product, factory.Within(product, asked), done=step)
            step(COMPARE)
            most = factory.Most(plans["Fewest parcels"])
            step(MOST_OUTPUT, most)
            first = plans["Fewest parcels"]
            unlocks = Unlocks(first.layout.switch).For(product, asked / first.copies)
            step(RESEARCH_TIPS)
            if first.copies > 1:
                plans_log.info("  One block of it, to build %s times", first.copies)
            plans_log.info("Done in %.1f s", time.monotonic() - began)
            return TreeView({**plans, MOST_OUTPUT: most}, asked, ahead, unlocks).Page()
        finally:
            cls.jobs.pop(job, None)
            cls.stopped.discard(job)

    # CODE_INTERACT: How far a plan is for the panel's progress list; a stopped plan ends at its next step, and the next plan starts on a fresh Factory.
    @classmethod
    def Progress(cls, job: str, stop: bool = False) -> dict:
        if stop and job in cls.jobs:
            cls.stopped.add(job)
            cls.factories.clear()
        return {"steps": STEPS, "done": list(cls.jobs.get(job, []))}

    # INFO: The Item Uses and Supply Check pages: what a rate can feed, or whether it reaches a chosen product rate.
    @classmethod
    def Reach(cls, ask: dict[str, str]) -> str:
        have = require_number("Rate you have", ask.get("have"), above=0)
        game_log.info("Working out what %s %s per tick can make", f"{have:,.10g}", ask.get("item", ""))
        product = ask.get("product") or None
        want = require_number("Rate you want", ask.get("rate"), above=0) if product else None
        return ReachView(cls._switch(ask)[0], ask.get("item", ""), have, product, want).Page()

    # SPECIAL_CASE: Custom mode has all research, and each tier can go up to the game's max.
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
        # SPECIAL_CASE: A stopped plan or a closed game no longer waits for its answer.
        try:
            self.end_headers()
            self.wfile.write(body)
        except ConnectionError:
            game_log.info("The game stopped waiting for %s", urlparse(self.path).path)

    # INFO: Every answer has its own line where the work is done, so the plain list of requests is left out.
    def log_message(self, format, *args):
        pass


# INFO: Answers the game until it closes; after an update it waits for the new version, or goes on itself if that didn't start.
def serve(port: int = PORT) -> None:
    log.info("Version %s is ready and waits for the game on 127.0.0.1:%s. Ctrl+C stops it.", VERSION, port)
    try:
        while True:
            Bridge.updating = False
            with ThreadingHTTPServer(("127.0.0.1", port), Bridge) as server:
                server.serve_forever()
            if not Bridge.updating:
                return
            newer = Bridge.updater.HandOver(port)
            if newer:
                newer.wait()
                return
            install()
    except KeyboardInterrupt:
        pass


# CODE_INTERACT: The version that started this one holds its input open, so this one stops when that one or the game does.
def follow_parent() -> None:
    sys.stdin.buffer.read()
    os._exit(0)
