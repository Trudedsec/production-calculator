from __future__ import annotations

import json
import logging
import math
import traceback
from collections.abc import Callable, Iterable, Mapping
from difflib import get_close_matches
from pathlib import Path
from typing import Any, TypeVar

PROJECT = Path(__file__).resolve().parent.parent
MAX_CHOICES_SHOWN = 12

log = logging.getLogger("calculator")
Value = TypeVar("Value")


class CalcError(Exception):
    """Base for every problem the calculator knows how to explain."""


class DataFileError(CalcError):
    pass


class CycleError(CalcError):
    pass


class InvalidInput(CalcError, ValueError):
    pass


class ConfigError(InvalidInput):
    pass


class LinkError(InvalidInput):
    pass


class NoUsableOption(CalcError):
    pass


class NotAvailable(CalcError):
    """The mode, your research or your own switch doesn't allow it."""


class UnknownOption(InvalidInput):
    pass


class RecipeNotFound(UnknownOption):
    pass


def lookup(
    table: Mapping[Any, Value], key: Any, what: str, error: type[UnknownOption] = UnknownOption
) -> Value:
    if key in table:
        return table[key]
    choices = [str(choice) for choice in table]
    close = get_close_matches(str(key), choices, n=1)
    if close:
        hint = f" Did you mean '{close[0]}'?"
    elif len(choices) <= MAX_CHOICES_SHOWN:
        hint = f" Choose from: {', '.join(choices)}."
    else:
        hint = ""
    raise error(f"Unknown {what} '{key}'.{hint}")


def require_number(
    name: str, value: Any, *, minimum: float | None = None, above: float | None = None
) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise InvalidInput(f"{name} must be a number, got {value!r}.") from None
    if not math.isfinite(number):
        raise InvalidInput(f"{name} must be a finite number, got {value!r}.")
    if minimum is not None and number < minimum:
        raise InvalidInput(f"{name} must be at least {minimum:g}, got {number:g}.")
    if above is not None and number <= above:
        raise InvalidInput(f"{name} must be more than {above:g}, got {number:g}.")
    return number


def require_whole(name: str, value: Any, *, minimum: int = 0) -> int:
    number = require_number(name, value, minimum=minimum)
    if number != int(number):
        raise InvalidInput(f"{name} must be a whole number, got {number:g}.")
    return int(number)


def require_keys(config: Mapping[str, Any], keys: Iterable[str], owner: str) -> None:
    missing = [key for key in keys if key not in config]
    if missing:
        raise ConfigError(f"{owner} is missing settings: {', '.join(missing)}.")


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise DataFileError(f"Can't open {path}: {error.strerror}.") from error
    except ValueError as error:
        raise DataFileError(f"{path} is not valid JSON: {error}.") from error


def trail(error: BaseException) -> list[str]:
    """Project lines the error passed through, starting where it happened."""
    lines: list[str] = []
    for frame in reversed(traceback.extract_tb(error.__traceback__)):
        path = Path(frame.filename).resolve()
        if path == Path(__file__).resolve() or not path.is_relative_to(PROJECT) or ".venv" in path.parts:
            continue
        line = f"{path.relative_to(PROJECT)}:{frame.lineno} in {frame.name}"
        if line not in lines:
            lines.append(line)
    return lines


def describe(error: BaseException) -> str:
    where = [f"  {'at' if i == 0 else 'from'} {line}" for i, line in enumerate(trail(error))]
    return "\n".join([f"{type(error).__name__}: {error}", *where])


def run(main: Callable[[], Any]) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        main()
    except CalcError as error:
        log.error(describe(error))
        return 1
    except Exception as error:
        log.exception("Unexpected bug. %s", describe(error))
        return 1
    return 0
