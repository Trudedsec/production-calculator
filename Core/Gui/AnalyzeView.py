from __future__ import annotations

import json

from Core.Data import game_buildings, item_names, shown_name
from Core.Gui.TreeView import PAGE, TreeView
from Core.Logic.Analyzer import FactoryPlan

ANALYZE_PAGE = PAGE.with_name("analyze.html")


# INFO: Shows a copy from the game the way the calculator read it: its groups, parcels, buildings and links, also those to outside.
class AnalyzeView:
    def __init__(self, plan: FactoryPlan):
        self.plan = plan

    def Data(self) -> dict:
        buildings = game_buildings()
        items: set[str] = set()
        groups = []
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
                parcels.append({
                    "name": parcel.name, "kind": parcel.kind, "slots": [parcel.used_slots, parcel.slots],
                    "links": [links_used, parcel.links], "storage": parcel.storage,
                    "split": parcel.split, "parts": parts, "into": into, "out": out_of,
                    "from": [[item, end.name, end.kind] for item, end in from_outside],
                    "to": [[item, end.name, end.kind] for item, end in to_outside],
                })
            groups.append(parcels)
        return {
            "save": self.plan.save, "mode": self.plan.mode, "groups": groups, "links": len(self.plan.links),
            "names": {item: shown_name(item) for item in sorted(items)},
            "icons": TreeView._icons(items),
        }

    def Page(self) -> str:
        data = json.dumps(self.Data(), separators=(",", ":")).replace("<", "\\u003c")
        return ANALYZE_PAGE.read_text(encoding="utf-8").replace("/*DATA*/null", data)
