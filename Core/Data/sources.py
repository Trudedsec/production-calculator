from __future__ import annotations

import re

# INFO: Infinite mode Sources: a woken Source gives 4 a tick, and each rank doubles it, up to rank 17.
SOURCE_WAKE_RATE = 4
SOURCE_TOP_RANK = 17


# CALC_MATH: Rate = 4 x 2^rank; rank 0 is a Source that was only woken.
def rank_rate(rank: int) -> int:
    return SOURCE_WAKE_RATE * 2 ** rank


# INFO: A Source's rate from the rank id in the save; "copperOre:scale-7" gives 512.
def source_rate(rung: str | None, awake: bool = True) -> float | None:
    if not awake:
        return 0.0
    if not isinstance(rung, str) or not rung:
        return None
    if rung.endswith(":wake"):
        return rank_rate(0)
    found = re.search(r"-(\d+)$", rung)
    if not found or not 1 <= int(found[1]) <= SOURCE_TOP_RANK:
        return None
    return rank_rate(int(found[1]))
