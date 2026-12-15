from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from Core.Data import BeaconInfo, ParcelType, ingredients_of
from Core.errors import InvalidInput, NoUsableOption, lookup, require_keys, require_whole
from Core.Logic.Nodes import TOLERANCE
from Core.Logic.Options import ParcelOption


@dataclass(frozen=True)
class Job:
    item: str
    output: float
    energy: float
    inputs: tuple[tuple[str, float, float], ...]
    byproducts: tuple[tuple[str, float, float], ...]
    out_link: float


@dataclass(frozen=True)
class Fit:
    output: float
    running: float
    links: tuple[int, ...]
    extenders: int


# CALC_MATH: How often a building can craft when its inputs arrive slower than it uses them.
@lru_cache(maxsize=None)
def fill_pace(needs: tuple[float, ...], arrives: tuple[float, ...], running: float, storage: float) -> float:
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


# INFO: Works out what a parcel makes with any mix of makers and beacons.
class Producer:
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

    # CALC_MATH: What the parcel makes and the links it needs, or the reason it can't be built.
    def Try(self, job: Job, parcel: ParcelType, makers: int, beacons: int, kind: str | None) -> Fit | str:
        bonus, speed = self.boost(kind, beacons)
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
            links = [1] * len(flows)
            while True:
                shares = [count * link / rate for count, (rate, link) in zip(links, flows)]
                if min(shares) >= 1 or makers + beacons > self._room(parcel, sum(links) + 1):
                    break
                links[shares.index(min(shares))] += 1
            share = self._pace(job, parcel, running, flows, links)
            for i in range(len(links)):
                while links[i] > 1:
                    fewer = [*links[:i], links[i] - 1, *links[i + 1:]]
                    if self._pace(job, parcel, running, flows, fewer) < share - TOLERANCE:
                        break
                    links = fewer

        extenders = max(0, sum(links) - parcel.connections) if self.switch.extenders else 0
        return Fit(output * share, running * share, tuple(links), extenders)

    def _pace(self, job: Job, parcel: ParcelType, running: float, flows: list[tuple[float, float]], links: list[int]) -> float:
        sent = [count * link / rate for count, (rate, link) in zip(links, flows)]
        carried = [count * link for count, (_, link) in zip(links, flows)][1:1 + len(job.inputs)]
        needs = tuple(qty for _, qty, _ in job.inputs)
        return min(1.0, sent[0], *sent[1 + len(job.inputs):], fill_pace(needs, tuple(carried), running, parcel.storage))

    def _room(self, parcel: ParcelType, links: int) -> int:
        return parcel.room(links, self.switch.connection_tech, self.switch.extenders)

    def Option(self, job: Job, parcel: ParcelType, makers: int, beacons: int, kind: str | None, fit: Fit) -> ParcelOption:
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

    def boost(self, kind: str | None, beacons: int) -> tuple[float, float]:
        bonus = lookup(self.bonus, kind, "beacon type") * beacons if kind and beacons else 0.0
        return bonus, 1 + bonus if kind == "Speed" else 1.0

    # INFO: Adds makers one by one and keeps every count that makes more than the one before.
    def Fullest(self, job: Job, parcel: ParcelType, beacons: int, kind: str | None) -> tuple[list[tuple[int, Fit]], str | None]:
        fits: list[tuple[int, Fit]] = []
        for makers in range(1, parcel.slots - beacons + 1):
            fit = self.Try(job, parcel, makers, beacons, kind)
            if isinstance(fit, str):
                return fits, fit
            if not fits or fit.output > fits[-1][1].output + TOLERANCE:
                fits.append((makers, fit))
        return fits, None

    def Setup(
        self, item: str, makers=None, Bec_Qty=None, beacon_type: str = "Speed", parcel: str | None = None,
        last: bool = False, byproducts: bool = False,
    ) -> ParcelOption:
        job = self.Prepare(item, last, byproducts)
        kind = max(self.parcels.values(), key=lambda p: p.slots) if parcel is None else lookup(self.parcels, parcel, "parcel")
        beacons = require_whole("Beacons", self.bec_qty if Bec_Qty is None else Bec_Qty, minimum=0)
        b_type = BeaconInfo.kind(beacon_type)

        if makers is not None:
            makers = require_whole("Makers", makers, minimum=1)
            fit = self.Try(job, kind, makers, beacons, b_type)
            if isinstance(fit, str):
                raise InvalidInput(fit)
            return self.Option(job, kind, makers, beacons, b_type, fit)

        fits, why = self.Fullest(job, kind, beacons, b_type)
        if not fits:
            raise NoUsableOption(why) if why else InvalidInput(f"{beacons} beacons leave no slots for makers in a {kind.name} parcel.")
        makers, fit = fits[-1]
        return self.Option(job, kind, makers, beacons, b_type, fit)
