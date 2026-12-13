from __future__ import annotations

import base64
import json
import re
from collections.abc import Mapping
from dataclasses import asdict
from pathlib import Path

from Core.Data.names import find_icon, shown_name
from Core.errors import InvalidInput
from Core.Logic.Factory import Blueprint, Factory
from Core.Logic.Tree import FactoryTree

PAGE = Path(__file__).with_name("tree.html")
TEMP = Path(__file__).resolve().parent.parent / "Resources" / "Temp"


class TreeView:
    """The plans as one web page you can click through. It needs no internet and no server."""

    def __init__(self, blueprints: Mapping[str, Blueprint]):
        if not blueprints:
            raise InvalidInput("There is no plan to show.")
        self.same = Factory.Same(blueprints)
        self.trees = {goal: FactoryTree(blueprint) for goal, blueprint in blueprints.items()}
        first = next(iter(self.trees.values()))
        self.product, self.rate, self.mode = first.plan.product, first.plan.rate, first.switch.mode.name
        self.chain = first.switch.chain.production_chain

    def Data(self) -> dict:
        """Everything the page shows, in plain numbers and text."""
        items = {item for tree in self.trees.values() for item in tree.branches}
        return {
            "product": self.product,
            "rate": self.rate,
            "mode": self.mode,
            "names": {item: shown_name(item) for item in sorted(items | set(self.chain))},
            "icons": self._icons(items),
            "same": self.same,
            "plans": [self._plan(goal, tree) for goal, tree in self.trees.items()],
        }

    def Page(self) -> str:
        data = json.dumps(self.Data(), separators=(",", ":")).replace("<", "\\u003c")
        return PAGE.read_text(encoding="utf-8").replace("/*DATA*/null", data)

    def Save(self, path: Path | str | None = None) -> Path:
        """Without a path it goes to Core/Resources/Temp, over the last one for the same product."""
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
    def _plan(goal: str, tree: FactoryTree) -> dict:
        blueprint = tree.blueprint
        layout, run = blueprint.layout, blueprint.run
        return {
            "goal": goal,
            "works": blueprint.works,
            "held_back_by": run.held_back_by,
            "output": run.output,
            "parcels": len(layout.parcels),
            "power_parcels": len(layout.power),
            "nodes": len(layout.nodes),
            "total": layout.total_parcels,
            "links": len(layout.wires),
            "power": run.power_used,
            "raw": sum(run.raw.values()),
            "first_output": run.first_output,
            "notes": [*layout.notes, *(problem.message for problem in blueprint.plan.problems)],
            "roots": tree.roots,
            "items": {item: asdict(branch) | {"spare": branch.spare} for item, branch in tree.branches.items()},
            "routes": {
                item: [start, nodes, end]
                for item, start, nodes, end in blueprint.Nodes().itertuples(index=False, name=None)
            },
        }
