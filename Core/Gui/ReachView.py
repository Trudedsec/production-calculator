from __future__ import annotations

import json
from dataclasses import asdict

from Core.Data import shown_name
from Core.Gui.TreeView import PAGE, TreeView
from Core.Logic.RecipeBreakDown import BreakdownEngine
from Core.Logic.Selector import Selector

REACH_PAGE = PAGE.with_name("reach.html")


# INFO: Turns "I have this much of an item" into a page: everything the research can build from it, or whether it makes a chosen product.
class ReachView:
    def __init__(self, switch: Selector, item: str, have: float, product: str | None = None, want: float | None = None):
        self.switch = switch
        self.engine = BreakdownEngine(switch.chain)
        self.item, self.have = item, have
        self.product, self.want = product, want

    def Data(self) -> dict:
        if self.product:
            reach = self.engine.reach(self.item, self.have, self.product, self.want)
            body = {"kind": "check", **asdict(reach), "can": reach.can, "left": reach.left, "locked": self._locked(self.product)}
            items = {self.item, self.product, *reach.between, *reach.also}
        else:
            supported = self.engine.supported_by(self.item, self.have)
            steps = self.engine.steps_away(self.item)
            rows = [
                {
                    "product": product, "rate": rate, "steps": steps[product],
                    "also": {name: qty for name, qty in self.engine.raw_requirements(product, rate).items() if name != self.item},
                }
                for product, rate in supported.items() if not self._locked(product)
            ]
            rows.sort(key=lambda row: (row["steps"], -row["rate"]))
            body = {"kind": "supports", "item": self.item, "have": self.have, "rows": rows, "locked": len(supported) - len(rows)}
            items = {self.item, *supported, *(name for row in rows for name in row["also"])}
        return {
            "mode": self.switch.mode.name,
            "names": {item: shown_name(item) for item in sorted(items)},
            "icons": TreeView._icons(items),
            **body,
        }

    def Page(self) -> str:
        data = json.dumps(self.Data(), separators=(",", ":")).replace("<", "\\u003c")
        return REACH_PAGE.read_text(encoding="utf-8").replace("/*DATA*/null", data)

    def _locked(self, product: str) -> str:
        return next(iter(self.switch.missing(product).values()), "")
