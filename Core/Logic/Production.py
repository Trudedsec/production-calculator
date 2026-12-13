from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from Core.Data.beacons import BeaconInfo
from Core.Data.parcels import EXTENDER_SLOTS, ParcelType
from Core.Data.recipes import ingredients_of
from Core.errors import InvalidInput, NoUsableOption, lookup, require_keys, require_whole
from Core.Logic.Nodes import TOLERANCE
from Core.Logic.Options import ParcelOption


@dataclass(frozen=True)
class Job:
    """A recipe, together with what one link can carry of each item."""
    item: str
    output: float
    energy: float
    inputs: tuple[tuple[str, float, float], ...]      # (item, for one building, one link)
    byproducts: tuple[tuple[str, float, float], ...]  # only the ones that get a link
    out_link: float


@dataclass(frozen=True)
class Fit:
    """What a parcel does with this many makers in it."""
    output: float
    running: float  # how fast it uses its inputs. 1 is a maker without beacons.
    links: tuple[int, ...]  # output first, then inputs, then byproducts
    extenders: int


@lru_cache(maxsize=None)
def fill_pace(needs: tuple[float, ...], arrives: tuple[float, ...], running: float, storage: float) -> float:
    """Crafts per tick of one maker, when its inputs arrive slower than it can use them.

    A craft only starts once everything for it is there, and what doesn't fit in the
    parcel doesn't arrive. So this follows it tick by tick until the pattern repeats.
    """
    stock = tuple(0.0 for _ in needs)
    seen: dict[tuple[float, ...], tuple[int, int]] = {}
    crafts = tick = 0
    while stock not in seen and tick < 5000:
        seen[stock] = tick, crafts
        if all(have >= need for have, need in zip(stock, needs)):
            crafts += 1
            stock = tuple(have - need * running for have, need in zip(stock, needs))
        stock = tuple(round(min(have + rate, storage), 6) for have, rate in zip(stock, arrives))
        tick += 1
    since, before = seen.get(stock, (0, 0))
    return (crafts - before) / (tick - since)


class Producer:
    """The rules for one parcel. `switch` is the Selector."""
    REQUIRED = ("switch",)

    def __init__(self, config: dict):
        require_keys(config, self.REQUIRED, "Producer")
        self.switch = config["switch"]
        self.Resource_List = config.get("df_prod", [])
        self.bec_qty = config.get("prod_bec_qty", 0)
        self.chain = self.switch.chain
        self.limits = self.switch.limits
        self.parcels = self.switch.parcels
        self.bonus = self.switch.beacons
        self.bec_energy = self.switch.beacon_energy

    def Prepare(self, item: str, last: bool = False, byproducts: bool = False) -> Job:
        """`last`: it is the factory's product. `byproducts`: link those up as well."""
        recipe = self.chain.get_recipe(item)
        if item in self.switch.supply:
            raise InvalidInput(f"'{item}' is a raw material, not made in a parcel.")
        hub = self.switch.mode.raw_from == "hub"
        out_link = self.limits.parcel_limit
        return Job(
            item, recipe["output"], recipe["Energy"],
            tuple(
                (name, qty, math.inf if hub and name in self.switch.supply else self.limits.output_limit)
                for name, qty in ingredients_of(recipe).items()
            ),
            tuple((name, qty, out_link) for name, qty in recipe.get("Byproduct", {}).items()) if byproducts else (),
            math.inf if hub and last else out_link,
        )

    def Try(self, job: Job, parcel: ParcelType, makers: int, beacons: int, speed: float, bonus: float) -> Fit | str:
        """Works it out, or says why it can't be built."""
        crowd, need = (f"{makers} makers", "need") if makers > 1 else ("1 maker", "needs")
        for name, qty, _ in job.inputs:
            if makers * qty * speed > parcel.storage + TOLERANCE:
                return f"{crowd} of '{job.item}' {need} {makers * qty * speed:g} {name} at once, but a {parcel.name} parcel holds {parcel.storage:g}."

        full_output = makers * job.output * (1 + bonus)
        output = min(full_output, parcel.storage)
        running = speed * output / full_output
        flows = [
            (output, job.out_link),
            *((makers * qty * running, link) for _, qty, link in job.inputs),
            *((makers * qty * (1 + bonus) * output / full_output, link) for _, qty, link in job.byproducts),
        ]
        links = [max(1, math.ceil(rate / link - TOLERANCE)) for rate, link in flows]
        share = 1.0
        if makers + beacons > self._room(parcel, sum(links)):
            if makers > 1 or makers + beacons > self._room(parcel, len(flows)):
                room = self._room(parcel, sum(links) if makers > 1 else len(flows))
                allowed = f"leave room for {room}" if room else "are more than it can have"
                return (
                    f"{crowd} + {beacons} beacons of '{job.item}' need {sum(links)} links, "
                    f"and in a {parcel.name} parcel those {allowed}."
                )
            # One maker can need more than its links carry (satellite, white science).
            # It still works, it just takes longer to fill up for every craft.
            links = [1] * len(flows)
            while True:
                shares = [count * link / rate for count, (rate, link) in zip(links, flows)]
                if min(shares) >= 1 or makers + beacons > self._room(parcel, sum(links) + 1):
                    break
                links[shares.index(min(shares))] += 1
            share = self._pace(job, parcel, running, flows, links)
            for i in range(len(links)):  # no links that don't speed it up
                while links[i] > 1:
                    fewer = [*links[:i], links[i] - 1, *links[i + 1:]]
                    if self._pace(job, parcel, running, flows, fewer) < share - TOLERANCE:
                        break
                    links = fewer

        extenders = max(0, sum(links) - parcel.connections) if self.switch.extenders else 0
        return Fit(output * share, running * share, tuple(links), extenders)

    def _pace(self, job: Job, parcel: ParcelType, running: float, flows: list[tuple[float, float]], links: list[int]) -> float:
        """Crafts per tick of one maker that has to wait for its inputs or its output."""
        sent = [count * link / rate for count, (rate, link) in zip(links, flows)]
        carried = [count * link for count, (_, link) in zip(links, flows)][1:1 + len(job.inputs)]
        needs = tuple(qty for _, qty, _ in job.inputs)
        return min(1.0, sent[0], *sent[1 + len(job.inputs):], fill_pace(needs, tuple(carried), running, parcel.storage))

    def _room(self, parcel: ParcelType, links: int) -> int:
        return parcel.room(links, self.switch.connection_tech, self.switch.extenders)

    def Option(self, job: Job, parcel: ParcelType, makers: int, beacons: int, kind: str | None, bonus: float, fit: Fit) -> ParcelOption:
        names = [job.item, *(name for name, _, _ in job.inputs), *(name for name, _, _ in job.byproducts)]
        made = fit.output / (makers * job.output)
        return ParcelOption(
            recipe=job.item,
            buildings=makers,
            output=round(fit.output, 6),
            max_connections=parcel.connections_at(makers + beacons, self.switch.connection_tech) + fit.extenders,
            inputs={name: round(makers * qty * fit.running, 6) for name, qty, _ in job.inputs},
            beacons=beacons,
            beacon_type=kind if beacons else None,
            energy=round(makers * job.energy * fit.running + beacons * self.bec_energy, 6),
            parcel=parcel.name,
            links=dict(zip(names, fit.links)),
            extenders=fit.extenders,
            byproducts={name: round(makers * qty * made, 6) for name, qty, _ in job.byproducts},
            idle=beacons * self.bec_energy,
        )

    def Setup(
        self, item: str, makers=None, Bec_Qty=None, beacon_type: str = "Speed", parcel: str | None = None,
        last: bool = False, byproducts: bool = False,
    ) -> ParcelOption:
        """One parcel, worked out. Left empty: your beacon count, and as many makers as fit.

        Without a parcel name it uses the biggest parcel you have.
        """
        job = self.Prepare(item, last, byproducts)
        kind = max(self.parcels.values(), key=lambda p: p.slots) if parcel is None else lookup(self.parcels, parcel, "parcel")
        beacons = require_whole("Beacons", self.bec_qty if Bec_Qty is None else Bec_Qty, minimum=0)
        b_type = BeaconInfo._normalize_type(beacon_type)
        bonus = lookup(self.bonus, b_type, "beacon type") * beacons if beacons else 0.0
        speed = 1 + bonus if b_type == "Speed" else 1.0

        if makers is not None:
            makers = require_whole("Makers", makers, minimum=1)
            fit = self.Try(job, kind, makers, beacons, speed, bonus)
            if isinstance(fit, str):
                raise InvalidInput(fit)
            return self.Option(job, kind, makers, beacons, b_type, bonus, fit)

        best: tuple[int, Fit] | None = None
        for count in range(1, kind.slots - beacons + 1):
            fit = self.Try(job, kind, count, beacons, speed, bonus)
            if isinstance(fit, str):
                if best is None:
                    raise NoUsableOption(fit)
                break
            if best is None or fit.output > best[1].output + TOLERANCE:  # more makers don't always make more
                best = count, fit
        if best is None:
            raise InvalidInput(f"{beacons} beacons leave no slots for makers in a {kind.name} parcel.")
        return self.Option(job, kind, best[0], beacons, b_type, bonus, best[1])
