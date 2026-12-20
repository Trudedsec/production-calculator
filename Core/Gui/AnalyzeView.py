from __future__ import annotations

import json

from Core.Data import game_buildings, item_names, shown_name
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
