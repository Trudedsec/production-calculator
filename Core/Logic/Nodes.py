from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field

from Core.Data.parcels import NODE as NODE_PARCEL
from Core.errors import ConfigError, LinkError, require_number

NODE = "node"
SOURCE = "source"
HUB_OUTPUT = "hub_output"
HUB_INPUT = "hub_input"
WAREHOUSE = "warehouse"

MAX_CONNECTIONS = NODE_PARCEL.connections
TOLERANCE = 1e-6


# RESOURCE_LIMIT: What one link can carry per tick.
@dataclass(frozen=True)
class NodeLimits:
    edge_throughput: float
    node_multiplier: float
    max_connections: int = MAX_CONNECTIONS
    patch_cable: float = 1

    @classmethod
    def from_tech(cls, tech) -> NodeLimits:
        if tech.edge_throughput is None or tech.node_output_tech is None:
            raise ConfigError("Edge throughput and node output tiers must both be set.")
        return cls(tech.edge_throughput, tech.node_output_tech)

    @property
    def output_limit(self) -> float:
        return self.edge_throughput * self.node_multiplier * self.patch_cable

    @property
    def parcel_limit(self) -> float:
        return self.edge_throughput * self.patch_cable

    def link_limit(self, source_type: str, target_type: str) -> float:
        if source_type in (SOURCE, HUB_OUTPUT) or target_type == HUB_INPUT:
            return math.inf
        if source_type == NODE:
            return math.inf if target_type in (NODE, WAREHOUSE) else self.output_limit
        return self.parcel_limit


@dataclass(frozen=True)
class Link:
    parcel: str
    resource: str
    rate: float
    parcel_type: str = "production"


@dataclass(frozen=True)
class Problem:
    kind: str
    message: str
    needed: float
    available: float
    resource: str | None = None

    @property
    def severity(self) -> float:
        return math.inf if self.available <= 0 else self.needed / self.available


# INFO: Passes one kind of item on to other parcels, and says what is wrong with its links.
@dataclass
class Node:
    name: str
    limits: NodeLimits
    inputs: list[Link] = field(default_factory=list)
    outputs: list[Link] = field(default_factory=list)

    def add_input(self, parcel: str, resource: str, rate: float, parcel_type: str = "production") -> Link:
        return self._add(self.inputs, parcel, resource, rate, parcel_type)

    def add_output(self, parcel: str, resource: str, rate: float, parcel_type: str = "production") -> Link:
        return self._add(self.outputs, parcel, resource, rate, parcel_type)

    def _add(self, links: list[Link], parcel: str, resource: str, rate: float, parcel_type: str) -> Link:
        rate = require_number(f"Rate for '{resource}'", rate, above=0)
        if parcel == self.name:
            raise LinkError(f"'{self.name}' can't be linked to itself.")
        if self.resource not in (None, resource):
            raise LinkError(f"'{self.name}' already carries '{self.resource}'. A node can only carry one kind of item.")
        if any(link.parcel == parcel for link in links):
            raise LinkError(f"'{parcel}' and '{self.name}' are already linked for '{resource}'.")
        link = Link(parcel, resource, rate, parcel_type)
        links.append(link)
        return link

    @property
    def resource(self) -> str | None:
        return next((link.resource for link in [*self.inputs, *self.outputs]), None)

    @property
    def connections_used(self) -> int:
        return len(self.inputs) + len(self.outputs)

    @property
    def connections_free(self) -> int:
        return self.limits.max_connections - self.connections_used

    @property
    def supply(self) -> float:
        return sum(link.rate for link in self.inputs)

    @property
    def demand(self) -> float:
        return sum(link.rate for link in self.outputs)

    @property
    def balance(self) -> float:
        return self.supply - self.demand

    def problems(self) -> list[Problem]:
        found: list[Problem] = []
        limits = self.limits

        if self.connections_used > limits.max_connections:
            found.append(Problem(
                "connections",
                f"{self.name} uses {self.connections_used} of {limits.max_connections} connections.",
                self.connections_used, limits.max_connections,
            ))

        ends = [(link, limits.link_limit(link.parcel_type, NODE), link.parcel, self.name) for link in self.inputs]
        ends += [(link, limits.link_limit(NODE, link.parcel_type), self.name, link.parcel) for link in self.outputs]
        for link, cap, source, target in ends:
            if link.rate > cap + TOLERANCE * max(1.0, link.rate):
                found.append(Problem(
                    "link",
                    f"{source} -> {target} needs {link.rate:g} {link.resource}, but the link carries {cap:g}.",
                    link.rate, cap, link.resource,
                ))

        if self.demand > self.supply + TOLERANCE * max(1.0, self.demand):
            found.append(Problem(
                "shortage",
                f"{self.name} needs {self.demand:g} {self.resource}, but only {self.supply:g} arrives.",
                self.demand, self.supply, self.resource,
            ))
        return sorted(found, key=lambda p: p.severity, reverse=True)

    def is_valid(self) -> bool:
        return not self.problems()


def nodes_needed(links: int, limits: NodeLimits) -> int:
    if links == 0:
        return 0
    return max(1, math.ceil((links - 2) / (limits.max_connections - 2)))


def minimum_nodes(inputs: Iterable[Link], outputs: Iterable[Link], limits: NodeLimits) -> int:
    links: defaultdict[str, int] = defaultdict(int)
    for link in [*inputs, *outputs]:
        links[link.resource] += 1
    return sum(nodes_needed(count, limits) for count in links.values())
