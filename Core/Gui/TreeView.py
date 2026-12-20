from __future__ import annotations

import base64
import json
import re
from collections.abc import Mapping
from dataclasses import asdict
from pathlib import Path

from Core.Data import (
    EXTENDER, EXTENDER_SLOTS, POWER, POWER_SOURCES, BeaconInfo, building_names, find_icon, maker_name, shown_name,
)
from Core.errors import TEMP, InvalidInput
from Core.Logic.BuildCost import BuildCost
from Core.Logic.Factory import Blueprint, Factory
from Core.Logic.Tick import UNLIMITED
from Core.Logic.Tree import FactoryTree

PAGE = Path(__file__).with_name("tree.html")


# INFO: Turns the plans into one web page you can click through.
class TreeView:
    def __init__(self, blueprints: Mapping[str, Blueprint]):
        if not blueprints:
            raise InvalidInput("There is no plan to show.")
        self.same = Factory.Same(blueprints)
        self.trees = {goal: FactoryTree(blueprint) for goal, blueprint in blueprints.items()}
        self.costs = {goal: BuildCost(blueprint) for goal, blueprint in blueprints.items()}
        first = next(iter(self.trees.values()))
        self.product, self.rate, self.mode = first.plan.product, first.plan.rate, first.switch.mode.name
        self.chain = first.switch.chain.production_chain

    def Data(self) -> dict:
        items = {item for tree in self.trees.values() for item in tree.branches}
        items |= {item for cost in self.costs.values() for bill in cost.bills for item in [bill.what, *bill.each] if item in self.chain}
        return {
            "product": self.product,
            "rate": self.rate,
            "mode": self.mode,
            "names": {item: shown_name(item) for item in sorted(items | set(self.chain))},
            "icons": self._icons(items),
            "same": self.same,
            "plans": [self._plan(goal, tree) | {"build": self._build(self.costs[goal])} for goal, tree in self.trees.items()],
        }

    def Page(self) -> str:
        data = json.dumps(self.Data(), separators=(",", ":")).replace("<", "\\u003c")
        return PAGE.read_text(encoding="utf-8").replace("/*DATA*/null", data)

    def Save(self, path: Path | str | None = None) -> Path:
        if path is None:
            path = TEMP / (re.sub(r"[^\w.]+", "_", f"{self.product}_{self.rate:.10g}_{self.mode}") + ".html")
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.Page(), encoding="utf-8")
        return path

    @staticmethod
    def _icons(items: set[str]) -> dict[str, str]:
        found = {item: find_icon(item) for item in sorted(items)}
        return {
            item: "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()
            for item, path in found.items() if path is not None
        }

    @staticmethod
    def _build(cost: BuildCost) -> dict:
        return {"bills": [asdict(bill) | {"total": bill.total} for bill in cost.bills], "total": cost.total}

    @staticmethod
    def _plan(goal: str, tree: FactoryTree) -> dict:
        blueprint = tree.blueprint
        layout, run = blueprint.layout, blueprint.run
        return {
            "goal": goal,
            "works": blueprint.works,
            "held_back_by": run.held_back_by,
            "output": run.output,
            "estimate": blueprint.plan.estimate,
            "parcels": len(layout.parcels),
            "power_parcels": len(layout.power),
            "nodes": len(layout.nodes),
            "total": layout.total_parcels,
            "links": len(layout.wires),
            "power": run.power_used,
            "raw": run.raw_used,
            "first_output": run.first_output,
            "notes": blueprint.notes,
            "roots": tree.roots,
            "items": {item: asdict(branch) | {"spare": branch.spare} for item, branch in tree.branches.items()},
            "routes": {
                item: [start, nodes, end]
                for item, start, nodes, end in blueprint.Nodes().itertuples(index=False, name=None)
            },
            **TreeView._network(blueprint),
        }

    # INFO: Every link of the layout by item with what it carried in the simulation, what each end is and what is wrong with it.
    @staticmethod
    def _network(blueprint: Blueprint) -> dict:
        layout, flows = blueprint.layout, blueprint.run.flows
        wires: dict[str, list[list]] = {}
        for wire in layout.wires:
            links = wires.setdefault(wire.item, [])
            carried = flows[wire.item][len(links)] if wire.item in flows else 0.0
            links.append([wire.source, wire.target, carried, None if wire.limit >= UNLIMITED else wire.limit])
        places = {
            **{name: ["parcel", name.rsplit(" ", 1)[0]] for name in layout.parcels},
            **{name: ["power", POWER] for name in layout.power},
            **{name: ["supply", option.item] for name, option in layout.supply.items()},
            **{name: ["node", node.resource] for name, node in layout.nodes.items()},
            layout.exit: ["exit", blueprint.plan.product],
        }
        used = {name for links in wires.values() for link in links for name in link[:2]}
        trouble = {name: [problem.message for problem in node.problems()] for name, node in layout.nodes.items()}
        connections: dict[str, int] = {}
        for wire in layout.wires:
            for name in (wire.source, wire.target):
                connections[name] = connections.get(name, 0) + 1
        for name, option in layout.parcels.items():
            if connections.get(name, 0) > option.max_connections:
                trouble[name] = [f"{name} uses {connections[name]} of {option.max_connections} connections."]
        return {
            "wires": wires,
            "places": {name: place for name, place in places.items() if name in used},
            "trouble": {name: found for name, found in trouble.items() if found},
            "inside": TreeView._inside(blueprint),
        }

    # INFO: What is built inside each parcel, by the game's own building names, and how many of its slots that takes.
    @staticmethod
    def _inside(blueprint: Blueprint) -> dict:
        layout, switch, power = blueprint.layout, blueprint.layout.switch, blueprint.plan.power
        names = building_names()[0]
        inside = {}
        for name, option in layout.parcels.items():
            parts = [[maker_name(option.recipe), option.buildings]]
            if option.beacons:
                beacon = BeaconInfo.building(option.beacon_type, switch.beacon_tier)
                parts.append([names.get(beacon, f"{option.beacon_type} Beacon {switch.beacon_tier}"), option.beacons])
            if option.extenders:
                parts.append([names.get(EXTENDER, "Connection Extender"), option.extenders])
            used = option.buildings + option.beacons + option.extenders * EXTENDER_SLOTS
            inside[name] = {"parts": parts, "slots": [used, switch.parcels[option.parcel].slots], "parcel": option.parcel}
        source = POWER_SOURCES[switch.mode.name].get(power.source)
        for name, count in layout.power.items():
            building = names.get(source.building, f"{power.source.title()} power") if source else f"{power.source.title()} power"
            total = switch.parcels[power.parcel].slots if power.parcel in switch.parcels else count
            inside[name] = {"parts": [[building, count]], "slots": [count, total], "parcel": power.parcel}
        return inside
