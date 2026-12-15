"""Observable collection types."""

from collections.abc import Iterable

from .decorators import intercept_methods
from .events import Event


@intercept_methods(
    "append",
    "extend",
    "remove",
    "pop",
    "insert",
    "clear",
    "sort",
    "__setitem__",
    "__delitem__",
    "__iadd__",
    "__imul__",
    "reverse",
)
class MutableList[T](list[T]):
    """``list`` subclass that emits ``contentChanged`` after every mutation.

    Every mutating method (``append``, ``pop``, ``__setitem__``, ...) is
    intercepted and re-emits the list itself, which makes it easy to bind the
    list to a repository or a reactive view.
    """

    def __init__(
        self,
        data: Iterable[T] | None = None,
    ):
        super().__init__(data or ())
        self._event = Event[[MutableList[T]]]()

    @property
    def contentChanged(self) -> Event[["MutableList[T]"]]:
        return self._event


__all__ = ["MutableList"]
