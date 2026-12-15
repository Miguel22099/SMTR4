"""Shared aliases, protocols, sentinels and errors."""

from .aliases import Action, Optional
from .errors import IllegalExpression
from .protocols import (
    EventEmiter,
    FunctionWithExtras,
    HasId,
    HasValue,
    Observable,
    SupportsComparison,
    SupportsJsonTransform,
)
from .sentinel import Null, Nullable, NullType, Singleton

__all__ = [
    "Action",
    "EventEmiter",
    "FunctionWithExtras",
    "HasId",
    "HasValue",
    "IllegalExpression",
    "Observable",
    "Null",
    "Nullable",
    "NullType",
    "Optional",
    "Singleton",
    "SupportsComparison",
    "SupportsJsonTransform",
]
