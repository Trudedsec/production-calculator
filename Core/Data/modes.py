from dataclasses import dataclass

from Core.errors import UnknownOption

EMPIRE = "Factory Empire"
INFINITE = "Infinite"


@dataclass(frozen=True)
class Mode:
    """One of the game's modes. Link numbers are items per tick."""
    name: str
    raw_from: str                # what brings raw materials in: "hub" or "source"
    link: float | None           # what a link carries. None: set by the Edge Throughput tier
    node_multiplier: float | None  # node -> factory. None: set by the Node Output tier
    patch_cables: tuple[int, ...]  # link multiplier at patch cable tier 0, 1, 2
    also_called: tuple[str, ...]


MODES = {
    EMPIRE: Mode(EMPIRE, "hub", None, None, (1,), ("empire", "macro")),
    INFINITE: Mode(INFINITE, "source", 32, 1, (1, 4, 12), ("infinity", "micro")),
}


def find_mode(name: str) -> Mode:
    """Accepts the full name or a short one ("empire"), in any case."""
    wanted = str(name).strip().lower()
    for mode in MODES.values():
        if wanted == mode.name.lower() or wanted in mode.also_called:
            return mode
    raise UnknownOption(f"Unknown mode '{name}'. Choose from: {', '.join(MODES)}.")
