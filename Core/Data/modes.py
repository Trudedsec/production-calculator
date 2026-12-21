from dataclasses import dataclass

from Core.errors import UnknownOption

EMPIRE = "Factory Empire"
INFINITE = "Infinite"


@dataclass(frozen=True)
class Mode:
    name: str
    raw_from: str
    link: float | None
    node_multiplier: float | None
    patch_cables: tuple[int, ...]
    also_called: tuple[str, ...]


# INFO: The two game modes and how their rules differ.
MODES = {
    EMPIRE: Mode(EMPIRE, "hub", None, None, (1,), ("empire", "macro")),
    INFINITE: Mode(INFINITE, "source", 32, 1, (1, 4, 12), ("infinite", "infinity", "micro")),
}


def find_mode(name: str) -> Mode:
    wanted = str(name).strip().lower()
    for mode in MODES.values():
        if wanted == mode.name.lower() or wanted in mode.also_called:
            return mode
    raise UnknownOption(f"Unknown mode '{name}'. Choose from: {', '.join(MODES)}.")
