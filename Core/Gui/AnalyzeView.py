from __future__ import annotations

import json
from collections import defaultdict

from Core.Data import DRAWING, NO_BUILDINGS, ROUND_SHAPES, game_buildings, item_names, shown_name
from Core.Logic.Tick import UNLIMITED
from Core.Gui.TreeView import PAGE, TreeView
from Core.Logic.Analyzer import CopySim, FactoryPlan
from Core.Logic.Selector import Selector

ANALYZE_PAGE = PAGE.with_name("analyze.html")


# INFO: Shows a copy from the game: what it makes as built, what holds it back, and what it could make with its links fixed.
class AnalyzeView:
    def __init__(self, plan: FactoryPlan, switch: Selector):
        self.plan = plan
        self.switch = switch
        self.sim = CopySim(plan, switch)
        self.run = self.sim.Run()
        self.open = CopySim(plan, switch, open_links=True).Run()
        self.shorts = self.sim.Shorts()

    def Data(self) -> dict:
        buildings = game_buildings()
        items: set[str] = set(self.run.items)
        groups = []
        free = {}
        for group in self.plan.Groups():
            parcels = []
            for name in group:
                parcel = self.plan.parcels[name]
                into, out_of = self.plan.Ports(name)
                from_outside, to_outside = self.plan.Outside(name)
                parts = []
                for building, count in parcel.buildings:
                    shown, makes = buildings.get(building, (building, ()))
                    item = item_names().get(makes[0]) if makes else None
                    parts.append({"building": shown, "count": count, "item": item})
                    if item:
                        items.add(item)
                items |= {*into, *out_of, *(item for item, _ in from_outside + to_outside)}
                links_used = sum(into.values()) + sum(out_of.values()) + len(from_outside) + len(to_outside)
                free[name] = parcel.links - links_used
                parcels.append({
                    "name": parcel.name, "kind": parcel.kind, "slots": [parcel.used_slots, parcel.slots],
                    "links": [links_used, parcel.links], "storage": parcel.storage,
                    "split": parcel.split, "parts": parts, "into": into, "out": out_of,
                    "from": [[item, end.name, end.kind] for item, end in from_outside],
                    "to": [[item, end.name, end.kind] for item, end in to_outside],
                    "running": self._running(name),
                })
            groups.append(parcels)
        return {
            "save": self.plan.save, "mode": self.plan.mode, "groups": groups, "links": len(self.plan.links),
            "answers": self._answers(free),
            "map": self._map({name: self.plan.parcels[name].links - room for name, room in free.items()}),
            "names": {item: shown_name(item) for item in sorted(items)},
            "icons": TreeView._icons(items),
        }

    def _answers(self, free: dict[str, int]) -> dict:
        now, opened = self.run.items, self.open.items

        def rate(checks, item, field):
            return round(getattr(checks[item], field), 3) if item in checks else 0.0

        both = {*now, *opened}
        leaving = sorted(item for item in both if rate(now, item, "sent_out") > 0 or rate(opened, item, "sent_out") > 0)
        coming = sorted(item for item in both if rate(now, item, "taken_in") > 0 or rate(opened, item, "taken_in") > 0)
        fixes: dict[tuple, dict] = {}
        for short in self.shorts:
            key = (short.item, short.way, short.carry, short.need, short.each, short.others)
            fix = fixes.setdefault(key, {
                "item": short.item, "way": short.way, "carry": short.carry, "need": round(short.need, 3),
                "each": short.each, "more": short.more, "links": short.links, "parcels": [], "free": None,
                "lanes": self.sim.Lanes(short),
                "others": [[self.plan.parcels[other].name, free[other]] for other in short.others if other in self.plan.parcels],
            })
            fix["parcels"].append(self.plan.parcels[short.parcel].name)
            fix["free"] = free[short.parcel] if fix["free"] is None else min(fix["free"], free[short.parcel])
        names = game_buildings()
        return {
            "out": [[item, rate(now, item, "sent_out"), rate(opened, item, "sent_out")] for item in leaving],
            "in": [[item, rate(now, item, "taken_in"), rate(opened, item, "taken_in")] for item in coming],
            "math": [
                {
                    "item": item, "made_full": round(check.made_full, 3), "used_full": round(check.used_full, 3),
                    "made": round(check.made, 3), "used": round(check.used, 3), "taken_in": round(check.taken_in, 3),
                    "sent_out": round(check.sent_out, 3), "off": round(check.makers_off, 2), "maker": check.maker,
                }
                for item, check in sorted(now.items(), key=lambda pair: (-pair[1].made_full, pair[0]))
            ],
            "fixes": sorted(fixes.values(), key=lambda fix: fix["carry"] / fix["need"]),
            "power": [round(self.run.power_used, 2), round(self.run.power_made, 2)],
            "skipped": [[self.plan.parcels[name].name, names.get(building, (building,))[0]] for name, building in self.run.skipped],
        }

    # INFO: Lays the copy out the way the game draws it, at the parcels' own spots, with what each link carries in the run.
    def _map(self, used: dict[str, int]) -> dict | None:
        plan, look = self.plan, DRAWING
        if any(parcel.x is None or parcel.y is None for parcel in plan.parcels.values()):
            return None
        ins: defaultdict[str, list[str]] = defaultdict(list)
        outs: defaultdict[str, list[str]] = defaultdict(list)
        for link in plan.links + plan.links_out:
            ins[link.target] += [link.item] if link.item not in ins[link.target] else []
            outs[link.source] += [link.item] if link.item not in outs[link.source] else []
        spots = {name: (parcel.x, parcel.y, parcel.kind, used[name] >= parcel.links, parcel.name)
                 for name, parcel in plan.parcels.items()}
        xs = [x for x, *_ in spots.values()]
        for name, end in plan.outside.items():
            x, y = end.x, end.y
            if x is None or y is None:
                near = [spots[link.target if link.source == name else link.source][1]
                        for link in plan.links_out if name in (link.source, link.target)]
                x = min(xs) - 480 if outs[name] else max(xs) + 480
                y = sum(near) / len(near) if near else 0.0
                while any(abs(x - other[0]) < 1 and abs(y - other[1]) < 120 for other in spots.values()):
                    y += 144
            spots[name] = (x, y, end.kind, True, end.name)

        shares = {name: (running or {}).get("share") for name in plan.parcels for running in [self._running(name)]}
        boxes, handles = [], {}
        for name, (x, y, kind, full, shown) in spots.items():
            box = {"name": shown, "kind": kind, "outside": name in plan.outside, "share": shares.get(name)}
            if kind == "node":
                item = (ins[name] or outs[name] or [None])[0]
                cx, cy, reach = x + look["node_x"], y + look["node_y"], look["node_r"] + look["handle_gap"]
                box.update(shape="node", x=cx, y=cy, r=look["node_r"], item=item, handles=[])
                for side, items, dx in (("in", ins[name], -reach), ("out", outs[name], reach)):
                    for each in items:
                        handles[name, side, each] = (cx + dx, cy)
                    box["handles"].append({"side": side, "item": item, "x": cx + dx, "y": cy})
            elif kind in ROUND_SHAPES:
                item = (outs[name] or ins[name] or [None])[0]
                box.update(shape="notch", x=x, y=y, w=look["width"], h=look["height"], item=item, handles=[])
                for side, items, dx in (("in", ins[name], 0), ("out", outs[name], look["width"])):
                    for each in items:
                        handles[name, side, each] = (x + dx, y + look["height"] / 2)
                        box["handles"].append({"side": side, "item": each, "x": x + dx, "y": y + look["height"] / 2})
            else:
                works = self.sim.works.get(name, [])
                made = [item for work in works for item, _ in work.outputs]
                needed = [item for work in works for item, _ in work.inputs]
                inputs, outputs = list(ins[name]), sorted(outs[name])
                guess_in = guess_out = []
                if not full and kind not in NO_BUILDINGS:
                    guess_in = sorted(set(needed) - set(made) - set(inputs))
                    guess_out = sorted(set(made) - set(needed) - set(outputs))
                rows = max(len(outputs) + len(guess_out), len(inputs) + len(guess_in)) - 1 + (0 if full else 1)
                height = look["height"] + max(0, rows) * look["row"]
                box.update(shape="box", x=x, y=y, w=look["width"], h=height, item=made[0] if made else None, handles=[])
                for side, items, guessed, dx in (("in", inputs, guess_in, 0), ("out", outputs, guess_out, look["width"])):
                    for row, each in enumerate(items + guessed + ([None] if not full else [])):
                        spot = (x + dx, y + look["row"] + look["row"] * row)
                        if each in items:
                            handles[name, side, each] = spot
                        box["handles"].append({"side": side, "item": each, "x": spot[0], "y": spot[1], "guess": each in guessed})
            boxes.append(box)

        lines = []
        for run in self.run.links:
            link = run.link
            start, end = handles.get((link.source, "out", link.item)), handles.get((link.target, "in", link.item))
            if start and end:
                lines.append({
                    "from": start, "to": end, "item": link.item, "flow": round(run.carried, 3),
                    "limit": None if run.limit >= UNLIMITED else run.limit, "lanes": link.lanes,
                })
        return {"boxes": boxes, "links": lines}

    # INFO: How hard each parcel works in the run, and the first thing that holds it back.
    def _running(self, name: str) -> dict | None:
        kinds = [kind for kind in self.run.kinds if kind.parcel == name]
        if not kinds:
            return None
        share = min(kind.uptime for kind in kinds)
        short = next((short for short in self.shorts if short.parcel == name), None)
        why = None
        if short:
            why = [short.way, short.item, short.carry, round(short.need, 3)]
        else:
            slowest = min(kinds, key=lambda kind: kind.uptime)
            waits = max(slowest.short.items(), key=lambda pair: pair[1], default=None)
            if slowest.blocked > 0.5:
                why = ["blocked", slowest.item]
            elif waits and waits[1] > 0.05 and share < 0.995:
                why = ["waits", waits[0]]
        return {"share": round(share, 4), "why": why}

    def Page(self) -> str:
        data = json.dumps(self.Data(), separators=(",", ":")).replace("<", "\\u003c")
        return ANALYZE_PAGE.read_text(encoding="utf-8").replace("/*DATA*/null", data)
