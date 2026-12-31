"""Small functional utilities."""

import os
from collections.abc import Callable, Iterable


def money_format(val: int) -> str:
    """Format a number as currency with thousands separators, e.g. ``$ 1,234``."""
    return f"$ {val:,.0f}"


def percentage_format(val: float, decimals: int = 2) -> str:
    """Format a fraction (``0.5``) as a percentage string (``50.00%``)."""
    return f"{val:.{decimals}%}"


def remove_duplicates[T](items: Iterable[T]) -> list[T]:
    """Return the unique items as a list (order is not preserved)."""
    return list(set(items))


def flatten[T](items: Iterable[Iterable[T]]) -> Iterable[T]:
    """Lazily concatenate an iterable of iterables into one stream."""
    yield from (item for group in items for item in group)


def abs_path(base: str, path: str) -> str:
    """Resolve ``path`` relative to the directory containing ``base``."""
    basedir = os.path.dirname(base)
    return os.path.join(basedir, path)


def first[T](data: Iterable[T], criteria: Callable[[T], bool]) -> T | None:
    """Return the first item matching ``criteria``, or ``None`` if none does."""
    return next(filter(criteria, data), None)


__all__ = [
    "abs_path",
    "flatten",
    "money_format",
    "percentage_format",
    "remove_duplicates",
    "first",
]
