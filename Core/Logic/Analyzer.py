from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from Core.Data import EXTENDER, EXTENDER_SLOTS, item_names
from Core.errors import InvalidInput, require_number, require_whole


@dataclass(frozen=True)
class PlannedParcel:
    id: str
    name: str
    kind: str
    slots: int
    links: int
    storage: float
    buildings: tuple[tuple[str, int], ...]
    split: str = "equal-share"

    @property
    def used_slots(self) -> int:
        return sum(count * (EXTENDER_SLOTS if building == EXTENDER else 1) for building, count in self.buildings)


@dataclass(frozen=True)
class PlannedLink:
    source: str
    target: str
    item: str
    lanes: int = 1


@dataclass(frozen=True)
class OutsideEnd:
    name: str
    kind: str


# INFO: A player's own parcels and links as the game copied them (Ctrl+C), with the buildings in the order they were built.
class FactoryPlan:
    def __init__(self, data: Mapping):
        if not isinstance(data, Mapping) or not isinstance(data.get("parcels"), list):
            raise InvalidInput("That isn't a copy from the game: it has no parcels.")
        if not data["parcels"]:
            raise InvalidInput("Nothing was copied. Select parcels in the game and press Ctrl+C, then paste in the Calculator panel.")
        self.mode = str(data.get("mode", "macro"))
        self.save = str(data.get("save", ""))
        self.parcels = {parcel.id: parcel for parcel in map(self._parcel, data["parcels"])}
        self.outside = {str(key): OutsideEnd(str(end.get("name", key)), str(end.get("type", "unknown"))) for key, end in (data.get("outside") or {}).items()}
        links = [self._link(raw) for raw in data.get("links") or []]
        self.links = [link for link in links if link.source in self.parcels and link.target in self.parcels]
        self.links_out = [link for link in links if (link.source in self.parcels) != (link.target in self.parcels)]

    def Groups(self) -> list[list[str]]:
        joined: dict[str, set[str]] = {name: set() for name in self.parcels}
        for link in self.links:
            joined[link.source].add(link.target)
            joined[link.target].add(link.source)
        groups, seen = [], set()
        for start in self.parcels:
            if start in seen:
                continue
            group, waiting = [], [start]
            seen.add(start)
            while waiting:
                name = waiting.pop()
                group.append(name)
                for other in sorted(joined[name] - seen):
                    seen.add(other)
                    waiting.append(other)
            groups.append(sorted(group, key=lambda name: self.parcels[name].name))
        return sorted(groups, key=len, reverse=True)

    def Ports(self, parcel: str) -> tuple[dict[str, int], dict[str, int]]:
        into: dict[str, int] = {}
        out_of: dict[str, int] = {}
        for link in self.links:
            if link.target == parcel:
                into[link.item] = into.get(link.item, 0) + 1
            if link.source == parcel:
                out_of[link.item] = out_of.get(link.item, 0) + 1
        return into, out_of

    def Outside(self, parcel: str) -> tuple[list[tuple[str, OutsideEnd]], list[tuple[str, OutsideEnd]]]:
        unknown = OutsideEnd("a parcel outside the copy", "unknown")
        into = [(link.item, self.outside.get(link.source, unknown)) for link in self.links_out if link.target == parcel]
        out_of = [(link.item, self.outside.get(link.target, unknown)) for link in self.links_out if link.source == parcel]
        return into, out_of

    @staticmethod
    def _parcel(raw: Mapping) -> PlannedParcel:
        if not isinstance(raw, Mapping) or not raw.get("id"):
            raise InvalidInput("A copied parcel has no id.")
        name = str(raw.get("name") or raw["id"])
        buildings = tuple(
            (str(building), require_whole(f"'{building}' in {name}", count, minimum=0))
            for building, count in raw.get("buildings") or [] if count
        )
        return PlannedParcel(
            id=str(raw["id"]), name=name, kind=str(raw.get("type", "production")),
            slots=require_whole(f"Slots of {name}", raw.get("slots", 0), minimum=0),
            links=require_whole(f"Links of {name}", raw.get("links", 0), minimum=0),
            storage=require_number(f"Storage of {name}", raw.get("storage", 0), minimum=0),
            buildings=buildings, split=str(raw.get("split") or "equal-share"),
        )

    @staticmethod
    def _link(raw: Mapping) -> PlannedLink:
        if not isinstance(raw, Mapping) or not raw.get("source") or not raw.get("target"):
            raise InvalidInput("A copied link has no ends.")
        item = str(raw.get("item", ""))
        return PlannedLink(str(raw["source"]), str(raw["target"]), item_names().get(item, item), int(raw.get("lanes") or 1))
