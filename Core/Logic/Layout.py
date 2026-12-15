from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace

from Core.Data.parcels import BANKED, WAREHOUSE_CONNECTIONS
from Core.Data.power import COAL, COAL_ASH
from Core.Logic.Nodes import HUB_INPUT, HUB_OUTPUT, NODE, SOURCE, WAREHOUSE, Node, Problem
from Core.Logic.Options import ParcelOption
from Core.Logic.Plan import Plan
from Core.Logic.Selector import Selector
from Core.Logic.SupEng import SupplyOption
from Core.Logic.Tick import UNLIMITED, Wire


@dataclass(frozen=True)
class End:
    parcel: str
    links: int
    rate: float
    kind: str = "production"


# INFO: One middle node with the other nodes around it, so every maker works equally hard.
@dataclass(frozen=True)
class Star:
    front: int
    back: int
    makers: list[tuple[End, list[int]]]
    takers: list[tuple[End, list[int]]]


# INFO: Places every parcel and node of a plan and links them together.
class Layout:
    def __init__(self, plan: Plan, switch: Selector):
        self.plan = plan
        self.switch = switch
        self.limits = switch.limits
        self.parcels: dict[str, ParcelOption] = {}
        self.power: dict[str, int] = {}
        self.supply: dict[str, SupplyOption] = {}
        self.nodes: dict[str, Node] = {}
        self.wires: list[Wire] = []
        self.notes: list[str] = []

        self.from_hub = switch.mode.raw_from == "hub"
        self.exit = "hub input" if self.from_hub else "warehouse"
        if not self.from_hub and plan.product not in BANKED:
            self.notes.append(
                f"A warehouse doesn't take {plan.product}. Link the last node to whatever uses it next."
            )

        self._makers: defaultdict[str, list[End]] = defaultdict(list)
        self._takers: defaultdict[str, list[End]] = defaultdict(list)
        self._place_parcels()
        self._place_power()
        self._takers[plan.product].append(
            End(self.exit, 1, plan.rate, HUB_INPUT if self.from_hub else WAREHOUSE)
        )
        for item in [*plan.supply, *plan.steps, *(name for name in plan.byproducts if name not in plan.steps)]:
            self._link_up(item)

    @property
    def total_parcels(self) -> int:
        return len(self.parcels) + len(self.power) + len(self.nodes)

    def connections(self, name: str) -> int:
        return sum(name in (wire.source, wire.target) for wire in self.wires)

    def problems(self) -> list[Problem]:
        found = [problem for node in self.nodes.values() for problem in node.problems()]
        used: defaultdict[str, int] = defaultdict(int)
        for wire in self.wires:
            used[wire.source] += 1
            used[wire.target] += 1
        for name, option in self.parcels.items():
            if used[name] > option.max_connections:
                found.append(Problem(
                    "connections", f"{name} uses {used[name]} of {option.max_connections} connections.",
                    used[name], option.max_connections,
                ))
        doubles = len(self.wires) - len({(wire.source, wire.target, wire.item) for wire in self.wires})
        if doubles:
            found.append(Problem("connections", f"{doubles} links are there twice.", doubles, 0))
        return found

    def _place_parcels(self) -> None:
        plan = self.plan
        on_the_side: defaultdict[str, float] = defaultdict(float)
        for step in plan.steps.values():
            for item, qty in step.option.byproducts.items():
                on_the_side[item] += qty * step.parcels * step.uptime
        if COAL_ASH in plan.byproducts:
            on_the_side[COAL_ASH] += plan.power.coal_ash

        for item, step in plan.steps.items():
            option = step.option
            for number in range(1, step.parcels + 1):
                name = f"{item} {number}"
                self.parcels[name] = option
                self._makers[item].append(End(name, option.links[item], step.needed / step.parcels))
                for needed, qty in option.inputs.items():
                    self._takers[needed].append(End(name, option.links[needed], qty * step.uptime))
                for extra, qty in option.byproducts.items():
                    if extra in plan.byproducts:
                        rate = qty * step.uptime * min(1.0, plan.byproducts[extra] / on_the_side[extra])
                        self._makers[extra].append(End(name, option.links[extra], rate))

        self._ash_used = min(1.0, plan.byproducts.get(COAL_ASH, 0.0) / on_the_side[COAL_ASH]) if on_the_side[COAL_ASH] else 0.0

    def _place_power(self) -> None:
        power = self.plan.power
        for number in range(1, power.parcels + 1):
            name = f"{power.source} power {number}"
            self.power[name] = power.buildings
            if power.coal:
                self._takers[COAL].append(End(name, 1, power.coal / power.parcels))
            if power.coal_ash and self._ash_used:
                self._makers[COAL_ASH].append(End(name, 1, power.coal_ash * self._ash_used / power.parcels))

    def _link_up(self, item: str) -> None:
        makers, takers = self._makers[item], self._takers[item]
        if item in self.plan.supply:
            self._from_supply(item, takers)
        elif self.from_hub and item == self.plan.product:
            for end in makers:
                self._wire(end.parcel, "production", self.exit, HUB_INPUT, item)
        elif len(makers) == len(takers) == makers[0].links == takers[0].links == 1 and takers[0].kind == "production":
            self._wire(makers[0].parcel, "production", takers[0].parcel, "production", item)
        else:
            stars = self._stars(makers, takers)
            for star in stars:
                self._build(item, star)
            if item == self.plan.product and len(stars) > WAREHOUSE_CONNECTIONS:
                self.notes.append(
                    f"This takes {math.ceil(len(stars) / WAREHOUSE_CONNECTIONS)} warehouses, "
                    f"one has {WAREHOUSE_CONNECTIONS} connections."
                )

    def _from_supply(self, item: str, takers: list[End]) -> None:
        option = self.plan.supply[item]
        if self.from_hub:
            name = f"{item} hub output"
            self.supply[name] = option
            for end in takers:
                self._wire(name, HUB_OUTPUT, end.parcel, "production", item)
            return
        name = f"{item} source"
        self.supply[name] = option
        room = self.limits.max_connections - 1
        count = max(math.ceil(sum(end.links for end in takers) / room), max(end.links for end in takers))
        while (spread := self._spread(takers, [room] * count)) is None:
            count += 1
        nodes = [self._node(f"{item} node {number}") for number in range(1, count + 1)]
        for index, node in enumerate(nodes):
            rate = sum(end.rate / end.links for end, places in zip(takers, spread) if index in places)
            self._wire(name, SOURCE, node.name, NODE, item)
            node.add_input(name, item, rate, SOURCE)
        self._fan_out(item, nodes, zip(takers, spread))

    def _stars(self, makers: list[End], takers: list[End]) -> list[Star]:
        most = self.limits.max_connections
        count = math.ceil(sum(end.links for end in [*makers, *takers]) / (most * (most - 1)))
        while True:
            stars = [self._star(*group) for group in self._groups(makers, takers, count)]
            found = [star for star in stars if star is not None]
            if len(found) == count:
                return found
            count += 1

    @staticmethod
    def _groups(makers: list[End], takers: list[End], count: int) -> list[tuple[list[End], list[End]]]:
        made, needed = [0.0] * count, [0.0] * count
        groups: list[tuple[list[End], list[End]]] = [([], []) for _ in range(count)]
        for end in sorted(makers, key=lambda end: -end.rate):
            place = min(range(count), key=lambda i: made[i])
            made[place] += end.rate
            groups[place][0].append(end)
        for end in sorted(takers, key=lambda end: -end.rate):
            if end.kind == WAREHOUSE:
                for i, (_, users) in enumerate(groups):
                    users.append(replace(end, rate=end.rate * made[i] / sum(made)))
                    needed[i] += users[-1].rate
                continue
            place = min(range(count), key=lambda i: (needed[i] + end.rate) / made[i])
            needed[place] += end.rate
            groups[place][1].append(end)
        return [
            ([replace(end, rate=end.rate * needed[i] / made[i]) for end in group], users)
            for i, (group, users) in enumerate(groups)
        ]

    def _star(self, makers: list[End], takers: list[End]) -> Star | None:
        most = self.limits.max_connections
        links, users = sum(end.links for end in makers), sum(end.links for end in takers)
        takers = sorted(takers, key=lambda end: -end.rate / end.links)
        for around in range(most + 1):
            for front in range(around, -1, -1):
                if all(end.links == 1 for end in makers):
                    direct = [max(0, links - front * (most - 1))]
                else:
                    direct = [0, len(makers)]
                back = around - front
                for middle in direct:
                    room = min(most - around - middle, len(takers))
                    if room < 0 or links - middle > front * (most - 1) or users - room > back * (most - 1):
                        continue
                    into = self._around(makers, middle, front)
                    onward = self._around(takers, room, back)
                    if into is not None and onward is not None:
                        return Star(front, back, list(zip(makers, into)), list(zip(takers, onward)))
        return None

    def _around(self, ends: list[End], direct: int, count: int) -> list[list[int]] | None:
        rest = [replace(end, links=end.links - (index < direct)) for index, end in enumerate(ends)]
        spread = self._spread(rest, [self.limits.max_connections - 1] * count)
        if spread is None:
            return None
        return [[0] * (index < direct) + [place + 1 for place in places] for index, places in enumerate(spread)]

    def _build(self, item: str, star: Star) -> None:
        if star.front + star.back == 0:
            names = [f"{item} node"]
        else:
            names = [f"{item} middle", *(f"{item} in" for _ in range(star.front)), *(f"{item} out" for _ in range(star.back))]
        middle, *around = [self._node(name) for name in names]
        front, back = [middle, *around[:star.front]], [middle, *around[star.front:]]

        for end, places in star.makers:
            for place in places:
                self._wire(end.parcel, "production", front[place].name, NODE, item)
                front[place].add_input(end.parcel, item, end.rate / end.links, "production")
        for node in front[1:]:
            self._wire(node.name, NODE, middle.name, NODE, item)
            node.add_output(middle.name, item, node.supply, NODE)
            middle.add_input(node.name, item, node.supply, NODE)

        self._fan_out(item, back, star.takers)
        for node in back[1:]:
            self._wire(middle.name, NODE, node.name, NODE, item)
            middle.add_output(node.name, item, node.demand, NODE)
            node.add_input(middle.name, item, node.demand, NODE)

    def _fan_out(self, item: str, nodes: list[Node], takers: Iterable[tuple[End, list[int]]]) -> None:
        for end, places in takers:
            for place in places:
                self._wire(nodes[place].name, NODE, end.parcel, end.kind, item)
                nodes[place].add_output(end.parcel, item, end.rate / end.links, end.kind)

    @staticmethod
    def _spread(ends: list[End], room: list[int]) -> list[list[int]] | None:
        room = list(room)
        places: list[list[int]] = [[] for _ in ends]
        for index in sorted(range(len(ends)), key=lambda i: -ends[i].links):
            emptiest = sorted(range(len(room)), key=lambda i: -room[i])[:ends[index].links]
            if len(emptiest) < ends[index].links or any(room[node] < 1 for node in emptiest):
                return None
            for node in emptiest:
                room[node] -= 1
            places[index] = sorted(emptiest)
        return places

    def _node(self, name: str) -> Node:
        number, free = 1, name
        while free in self.nodes:
            number += 1
            free = f"{name} {number}"
        self.nodes[free] = Node(free, self.limits)
        return self.nodes[free]

    def _wire(self, source: str, source_kind: str, target: str, target_kind: str, item: str) -> None:
        self.wires.append(Wire(source, target, item, min(self.limits.link_limit(source_kind, target_kind), UNLIMITED)))
