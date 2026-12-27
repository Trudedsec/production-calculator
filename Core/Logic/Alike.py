from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Hashable, Iterable, Mapping
from dataclasses import dataclass

from Core.Logic.Tick import Wire


# INFO: Which places in a factory do exactly the same, so one of each kind can stand in for all of them.
@dataclass(frozen=True)
class Alike:
    stands_in: dict[str, str]
    sizes: Counter[str]


# EFFICIENCY_TUNING: Places start alike when they hold the same, and split up until alike places also have the same links to alike places.
def alike(holds: Mapping[str, Hashable], wires: Iterable[Wire]) -> Alike:
    links: defaultdict[str, list[tuple]] = defaultdict(list)
    kinds: dict[str, int] = {}
    seen: dict[Hashable, int] = {}
    for wire in wires:
        links[wire.source].append((wire.item, wire.limit, True, wire.target))
        links[wire.target].append((wire.item, wire.limit, False, wire.source))
    for name in [*holds, *(name for name in links if name not in holds)]:
        kinds[name] = seen.setdefault((name in holds, holds.get(name)), len(seen))

    while True:
        found: dict[Hashable, int] = {}
        after = {}
        for name, kind in kinds.items():
            around = Counter((item, limit, out, kinds[other]) for item, limit, out, other in links[name])
            after[name] = found.setdefault((kind, frozenset(around.items())), len(found))
        if len(found) == len(set(kinds.values())):
            break
        kinds = after

    first: dict[int, str] = {}
    stands_in = {name: first.setdefault(kind, name) for name, kind in kinds.items()}
    return Alike(stands_in, Counter(stands_in.values()))
