from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field

from Core.errors import ConfigError, LinkError, require_number

NODE = "node"
MAX_CONNECTIONS = 20
STORAGE = 1250.0
TOLERANCE = 1e-6


@dataclass(frozen=True)
class NodeLimits:
    edge_throughput: float
    node_multiplier: float
    max_connections: int = MAX_CONNECTIONS
    storage: float = STORAGE

    @classmethod
    def from_tech(cls, tech) -> NodeLimits:
        if tech.edge_throughput is None or tech.node_output_tech is None:
            raise ConfigError("Edge throughput and node output tiers must both be set.")
        return cls(tech.edge_throughput, tech.node_output_tech)

    @property
    def output_limit(self) -> float:
        return self.edge_throughput * self.node_multiplier

    def link_limit(self, source_type: str, target_type: str) -> float:
        if target_type == NODE:
            return math.inf
        if source_type == NODE:
            return self.output_limit
        return self.edge_throughput


@dataclass(frozen=True)
class Link:
    parcel: str
    resource: str
    rate: float
    parcel_type: str = "production"


@dataclass(frozen=True)
class Problem:
    kind: str  # "connections" | "link" | "storage" | "shortage"
    message: str
    needed: float
    available: float
    resource: str | None = None

    @property
    def severity(self) -> float:
        """How many times over the limit this is. Higher is worse."""
        return math.inf if self.available <= 0 else self.needed / self.available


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
        if any(link.parcel == parcel and link.resource == resource for link in links):
            raise LinkError(f"'{parcel}' and '{self.name}' are already linked for '{resource}'.")
        link = Link(parcel, resource, rate, parcel_type)
        links.append(link)
        return link

    @property
    def connections_used(self) -> int:
        return len(self.inputs) + len(self.outputs)

    @property
    def connections_free(self) -> int:
        return self.limits.max_connections - self.connections_used

    def supply(self) -> dict[str, float]:
        return _totals(self.inputs)

    def demand(self) -> dict[str, float]:
        return _totals(self.outputs)

    def balance(self) -> dict[str, float]:
        """Supply minus demand. Positive is spare, negative is short."""
        supply, demand = self.supply(), self.demand()
        return {r: supply.get(r, 0.0) - demand.get(r, 0.0) for r in sorted({*supply, *demand})}

    def problems(self) -> list[Problem]:
        """Worst first."""
        found: list[Problem] = []
        limits = self.limits

        if self.connections_used > limits.max_connections:
            found.append(Problem(
                "connections",
                f"{self.name} uses {self.connections_used} of {limits.max_connections} connections.",
                self.connections_used, limits.max_connections,
            ))

        for link in self.outputs:
            cap = limits.link_limit(NODE, link.parcel_type)
            if link.rate > cap + TOLERANCE:
                found.append(Problem(
                    "link",
                    f"{self.name} -> {link.parcel} needs {link.rate:g} {link.resource}, but the link carries {cap:g}.",
                    link.rate, cap, link.resource,
                ))

        supply, demand = self.supply(), self.demand()
        for resource, needed in demand.items():
            arriving = supply.get(resource, 0.0)
            if needed > arriving + TOLERANCE:
                found.append(Problem(
                    "shortage",
                    f"{self.name} needs {needed:g} {resource}, but only {arriving:g} arrives.",
                    needed, arriving, resource,
                ))
            # Only what leaves has to pass through. Extra supply just backs up.
            if needed > limits.storage + TOLERANCE:
                found.append(Problem(
                    "storage",
                    f"{self.name} must pass {needed:g} {resource}, but a node can pass {limits.storage:g}.",
                    needed, limits.storage, resource,
                ))

        return sorted(found, key=lambda p: p.severity, reverse=True)

    def is_valid(self) -> bool:
        return not self.problems()


def _totals(links: Iterable[Link]) -> dict[str, float]:
    totals: defaultdict[str, float] = defaultdict(float)
    for link in links:
        totals[link.resource] += link.rate
    return dict(totals)


def minimum_nodes(inputs: Iterable[Link], outputs: Iterable[Link], limits: NodeLimits) -> int:
    """Fewest nodes that could possibly handle these links.

    This is a lower bound for planning. The real layout can need more, because
    splitting a supplier across nodes or chaining nodes uses extra connections.
    """
    inputs, outputs = list(inputs), list(outputs)
    links = len(inputs) + len(outputs)
    if links == 0:
        return 0
    by_connections = math.ceil(links / limits.max_connections)
    busiest = max(_totals(outputs).values(), default=0.0)
    by_storage = math.ceil(busiest / limits.storage - TOLERANCE)
    return max(1, by_connections, by_storage)
