"""Common type aliases."""

from collections.abc import Callable
from typing import Any

type Action[**P] = Callable[P, Any]
type Optional[T] = T | None

__all__ = ["Action", "Optional"]
