from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Mapping

from Core.Data import DRAWING, NO_BUILDINGS, ROUND_SHAPES, game_buildings, item_names, shown_name
from Core.errors import CalcError, require_number
from Core.Gui.TreeView import PAGE, TreeView
from Core.Logic.Analyzer import CopyRun, CopySim, FactoryPlan, LinkShort, edit, improve
from Core.Logic.Factory import Factory
from Core.Logic.Optimizer import GOALS
from Core.Logic.Selector import Selector
from Core.Logic.Tick import UNLIMITED

ANALYZE_PAGE = PAGE.with_name("analyze.html")


# INFO: A copy from the game parcel by parcel: what each does now, the change to make to it, and what it does after, from the player's own inputs.
class AnalyzeView:
    def __init__(self, plan: FactoryPlan, switch: Selector, planner: Selector | None = None, inputs: Mapping | None = None):
        self.switch, self.planner = switch, planner
        self.inputs = self._inputs(inputs or {})
        self.plan = edit(plan, self.inputs)
        given = {"supply": self.inputs["supply"], "energy": self.inputs["power"]}
        self.sim = CopySim(self.plan, switch, **given)
        self.now = self.sim.Run()
        self.shorts = self.sim.Shorts()
        self.budgets = {budget.item: budget for budget in self.sim.Inputs()}
        self.fixed, self.changes = improve(self.plan, switch, **given)
        self.after_sim = CopySim(self.fixed, switch, **given)
        self.after = self.after_sim.Run()
        self.names = game_buildings()
        self.items: set[str] = set(self.now.items) | set(self.after.items)

    @staticmethod
    def _inputs(raw: Mapping) -> dict:
        supply = {
            str(name): require_number(f"Supply of {name}", rate, minimum=0)
            for name, rate in (raw.get("supply") or {}).items() if rate not in (None, "")
        }
        energy = raw.get("power")
        return {
            "supply": supply,
            "power": None if energy in (None, "") else require_number("Power", energy, minimum=0),
            "buildings": dict(raw.get("buildings") or {}),
            "links": dict(raw.get("links") or {}),
            "lanes": dict(raw.get("lanes") or {}),
            "cut": [list(map(str, cut)) for cut in raw.get("cut") or [] if len(cut) == 3],
        }

    def Data(self) -> dict:
        overview = self._overview()
        data = {
            "mode": self.plan.mode, "save": self.plan.save, "inputs": self.inputs, "lanes": self._most_lanes(),
            "overview": overview, "functions": self._functions(), "nodes": self._nodes(),
            "rebuild": self._rebuild(overview), "map": self._map(),
        }
        known = {item for item in self.items if item}
        data["names"] = {item: shown_name(item) for item in sorted(known)}
        data["icons"] = TreeView._icons(known)
        return data

    def _most_lanes(self) -> int:
        cables = self.switch.mode.patch_cables
        return min(self.switch.tiers["patch_cable"], len(cables) - 1) + 1 if self.switch.will("patch_cable") else 1

    def _overview(self) -> dict:
        now, after = self.now.items, self.after.items

        def rate(checks, item, field):
            return round(getattr(checks[item], field), 3) if item in checks else 0.0

        both = sorted({*now, *after})
        ends = []
        for name, end in self.plan.outside.items():
            gives = sorted(self.sim.feeds.get(name, ()))
            if gives:
                ends.append({
                    "id": name, "name": end.name, "kind": end.kind, "items": gives, "saved": end.rate,
                    "now": round(sum(run.carried for run in self.now.links if run.link.source == name), 3),
                    "after": round(sum(run.carried for run in self.after.links if run.link.source == name), 3),
                })
                self.items |= set(gives)
        return {
            "out": [[item, rate(now, item, "sent_out"), rate(after, item, "sent_out")]
                    for item in both if rate(now, item, "sent_out") or rate(after, item, "sent_out")],
            "in": [[item, rate(now, item, "taken_in"), rate(after, item, "taken_in")]
                   for item in both if rate(now, item, "taken_in") or rate(after, item, "taken_in")],
            "ends": ends,
            "inputs": [self._budget(budget) for budget in self.budgets.values()],
            "power": [round(self.now.power_used, 2), round(self.after.power_used, 2), round(self.now.power_share, 4)],
            "changes": sum(1 for change in self.changes if not change.why_not),
            "skipped": [[self.plan.parcels[name].name, self.names.get(building, (building,))[0]] for name, building in self.now.skipped],
        }

    # CALC_MATH: What one input can run: the parcels using it, what each needs at full speed, and how many of them it keeps at full speed.
    def _budget(self, budget) -> dict:
        needs = {round(need, 6) for _, need in budget.users}
        each = needs.pop() if len(needs) == 1 else None
        ends = [end for end, items in self.sim.feeds.items() if budget.item in items]
        self.items.add(budget.item)
        return {
            "item": budget.item, "supply": None if budget.supply is None else round(budget.supply, 3),
            "need": round(budget.need, 3), "share": round(budget.share, 4), "users": len(budget.users),
            "each": each, "full": None if budget.supply is None or not each else int(budget.supply // each + 1e-9),
            "from": [self._name(end) for end in ends],
            "saved": all(self.plan.outside[end].rate is not None and end not in self.inputs["supply"] for end in ends),
        }

    # INFO: Parcels grouped by what they make, each with its ports, its run now, the change to make and its run after.
    def _functions(self) -> list[dict]:
        groups: dict[tuple[str, ...], list[str]] = defaultdict(list)
        for name, parcel in self.plan.parcels.items():
            if parcel.kind == "node":
                continue
            makes = tuple(dict.fromkeys(work.outputs[0][0] for work in self.sim.works.get(name, ())))
            groups[makes].append(name)
        functions = []
        for makes, members in sorted(groups.items(), key=lambda pair: (not pair[0], pair[0])):
            parcels = [self._parcel(name) for name in sorted(members, key=lambda name: _natural(self.plan.parcels[name].name))]
            checks = [self.now.items[item] for item in makes if item in self.now.items]
            functions.append({
                "key": "+".join(makes) or "other", "items": list(makes), "parcels": parcels,
                "now": round(sum(parcel["now"]["total"] for parcel in parcels), 3),
                "after": round(sum(parcel["after"]["total"] for parcel in parcels), 3),
                "full": round(sum(parcel["full"] for parcel in parcels), 3),
                "inputs": sorted({port["item"] for parcel in parcels for port in parcel["ports"]
                                  if port["way"] == "in" and port["item"] in self.budgets}),
                "math": [{"item": check.item, "made_full": round(check.made_full, 3), "used_full": round(check.used_full, 3),
                          "off": round(check.makers_off, 2), "maker": check.maker} for check in checks],
            })
        return functions

    def _parcel(self, name: str) -> dict:
        parcel = self.plan.parcels[name]
        buildings = []
        for building, count in parcel.buildings:
            shown, makes = self.names.get(building, (building, ()))
            item = item_names().get(makes[0]) if makes else None
            buildings.append({"id": building, "shown": shown, "count": count, "item": item})
            self.items.add(item)
        return {
            "id": name, "name": parcel.name, "kind": parcel.kind, "slots": [parcel.used_slots, parcel.slots],
            "links": [self.plan.Used(name), parcel.links], "after_links": self.fixed.Used(name),
            "buildings": buildings, "ports": self._ports(name),
            "full": round(sum(kind.full for kind in self.now.kinds if kind.parcel == name), 3),
            "now": self._state(name, self.now, self.shorts),
            "after": self._state(name, self.after, self.after_sim.Shorts()),
            "changes": [self._change(change) for change in self.changes if change.parcel == name],
        }

    def _ports(self, name: str) -> list[dict]:
        flow: defaultdict[tuple[str, str], float] = defaultdict(float)
        for work in self.sim.works.get(name, ()):
            for item, qty in work.inputs:
                flow["in", item] += work.count * qty * work.speed
            for item, value in work.outputs:
                flow["out", item] += work.count * value * work.production
        for link in self.plan.links + self.plan.links_out:
            if name in (link.source, link.target):
                flow.setdefault(("in" if link.target == name else "out", link.item), 0.0)
        ports = []
        for (way, item), need in sorted(flow.items()):
            side = "target" if way == "in" else "source"
            wires = [(link, wire) for link, wire in self.sim.wires.get(item, ()) if getattr(wire, side) == name]
            carry = sum(wire.limit for _, wire in wires)
            others = dict.fromkeys(link.source if way == "in" else link.target for link, _ in wires)
            ports.append({
                "way": way, "item": item, "links": len(wires), "need": round(need, 3),
                "lanes": max((link.lanes for link, _ in wires), default=1),
                "carry": None if carry >= UNLIMITED else round(carry, 3),
                "other": [self._name(other) for other in others],
            })
            self.items.add(item)
        return ports

    def _state(self, name: str, run: CopyRun, shorts: list[LinkShort]) -> dict:
        kinds = [kind for kind in run.kinds if kind.parcel == name]
        if not kinds:
            return {"made": {}, "total": 0.0, "share": None, "why": None}
        share = min(kind.uptime for kind in kinds)
        short = next((short for short in shorts if short.parcel == name), None)
        taken = {item for work in self.sim.works.get(name, ()) for item, _ in work.inputs}
        tight = min((budget for item, budget in self.budgets.items() if item in taken), key=lambda budget: budget.share, default=None)
        why = None
        if tight and share < 0.995 and tight.share < 0.995 and (not short or tight.share <= short.carry / short.need + 0.005):
            why = ["input", tight.item, round(tight.supply, 3), round(tight.need, 3)]
        elif short:
            why = [short.way, short.item, round(short.carry, 3), round(short.need, 3)]
        elif share < 0.995:
            slowest = min(kinds, key=lambda kind: kind.uptime)
            waits = max(slowest.short.items(), key=lambda pair: pair[1], default=None)
            if slowest.blocked > 0.5:
                why = ["blocked", slowest.item]
            elif waits and waits[1] > 0.05:
                why = ["waits", waits[0]]
            elif run.power_share < 0.995:
                why = ["power", None]
        made: defaultdict[str, float] = defaultdict(float)
        for kind in kinds:
            made[kind.item] += kind.made
        return {"made": {item: round(rate, 3) for item, rate in made.items()}, "total": round(sum(made.values()), 3),
                "share": round(share, 4), "why": why}

    def _change(self, change) -> dict:
        return {"item": change.item, "way": change.way, "links": change.links, "lanes": change.lanes,
                "other": self._name(change.other) if change.other else "", "why_not": change.why_not,
                "cut": [change.parcel, change.other, change.item] if change.links < 0 else None}

    def _name(self, name: str) -> str:
        if name in self.plan.parcels:
            return self.plan.parcels[name].name
        return self.plan.outside[name].name if name in self.plan.outside else name

    def _nodes(self) -> list[dict]:
        every = self.plan.links + self.plan.links_out
        nodes = []
        for name, parcel in sorted(self.plan.parcels.items(), key=lambda pair: _natural(pair[1].name)):
            if parcel.kind != "node":
                continue
            nodes.append({
                "id": name, "name": parcel.name, "links": [self.plan.Used(name), parcel.links], "after_links": self.fixed.Used(name),
                "item": next((link.item for link in every if name in (link.source, link.target)), None),
                "now": round(sum(run.carried for run in self.now.links if run.link.target == name), 3),
                "after": round(sum(run.carried for run in self.after.links if run.link.target == name), 3),
                "changes": [self._change(change) for change in self.changes if change.parcel == name],
                "from": sorted({self._name(link.source) for link in every if link.target == name}, key=_natural),
                "to": sorted({self._name(link.target) for link in every if link.source == name}, key=_natural),
            })
        return nodes

    # INFO: The calculator's own plan for the copy's main output at the rate the changes reach, next to the copy.
    def _rebuild(self, overview: dict) -> dict | None:
        made = {kind.item for kind in self.after.kinds}
        products = [(after, item) for item, _, after in overview["out"] if item in made and after > 0]
        if self.planner is None or not products:
            return None
        rate, product = max(products)

        def theirs(run: CopyRun, plan: FactoryPlan) -> dict:
            return {
                "output": round(run.items[product].sent_out, 2), "parcels": sum(p.kind != "node" for p in plan.parcels.values()),
                "nodes": sum(p.kind == "node" for p in plan.parcels.values()), "links": len(plan.links + plan.links_out),
                "makers": sum(kind.count for kind in run.kinds), "in": round(sum(check.taken_in for check in run.items.values()), 2),
                "power": round(run.power_used, 1),
            }

        found = {"product": product, "rate": round(rate, 3), "now": theirs(self.now, self.plan), "after": theirs(self.after, self.fixed),
                 "made_here": [item for item, _, _ in overview["in"] if item not in self.switch.supply]}
        try:
            blueprint = Factory(self.planner).Build(product, rate, GOALS["Fewest parcels"])
        except CalcError as error:
            return {**found, "error": str(error)}
        plan, run = blueprint.plan, blueprint.run
        found["ours"] = {
            "output": round(run.output, 2), "parcels": len(blueprint.layout.parcels), "nodes": len(blueprint.layout.nodes),
            "links": len(blueprint.layout.wires), "makers": sum(step.parcels * step.option.buildings for step in plan.steps.values()),
            "in": round(run.raw_used, 2), "power": round(run.power_used, 1),
        }
        found["steps"] = [
            {"item": item, "parcels": step.parcels, "parcel": step.option.parcel, "buildings": step.option.buildings,
             "beacons": step.option.beacons, "beacon": step.option.beacon_type, "uptime": round(run.steps[item].uptime, 4)}
            for item, step in plan.steps.items()
        ]
        self.items |= set(plan.steps)
        return found

    # INFO: Lays the copy out the way the game draws it, at the parcels' own spots, with what each link carries now.
    def _map(self) -> dict | None:
        plan, look = self.plan, DRAWING
        if any(parcel.x is None or parcel.y is None for parcel in plan.parcels.values()):
            return None
        ins: defaultdict[str, list[str]] = defaultdict(list)
        outs: defaultdict[str, list[str]] = defaultdict(list)
        for link in plan.links + plan.links_out:
            ins[link.target] += [link.item] if link.item not in ins[link.target] else []
            outs[link.source] += [link.item] if link.item not in outs[link.source] else []
        spots = {name: (parcel.x, parcel.y, parcel.kind, plan.Used(name) >= parcel.links, parcel.name)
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

        boxes, handles = [], {}
        for name, (x, y, kind, full, shown) in spots.items():
            state = self._state(name, self.now, self.shorts) if name in plan.parcels else {"share": None}
            box = {"name": shown, "kind": kind, "outside": name in plan.outside, "share": state["share"]}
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
        for run in self.now.links:
            link = run.link
            start, end = handles.get((link.source, "out", link.item)), handles.get((link.target, "in", link.item))
            if start and end:
                lines.append({
                    "from": start, "to": end, "item": link.item, "flow": round(run.carried, 3),
                    "limit": None if run.limit >= UNLIMITED else run.limit, "lanes": link.lanes,
                })
        return {"boxes": boxes, "links": lines}

    def Page(self, copy: Mapping, server: str, ask: str) -> str:
        data = {**self.Data(), "copy": copy, "server": server, "ask": ask}
        text = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
        return ANALYZE_PAGE.read_text(encoding="utf-8").replace("/*DATA*/null", text)


def _natural(name: str) -> tuple:
    head = name.rstrip("0123456789")
    tail = name[len(head):]
    return head, int(tail) if tail else -1
