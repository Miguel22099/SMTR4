"""Signal declaration: a per-instance ``Event`` plus optional watched property."""

from typing import Any, Callable, Literal

from ..core import Event, Remember
from .base import Descriptor


class Signal[**T = []](Descriptor[Event[T]]):
    """Declares an event fired every time the watched attribute changes.

    ``Signal()`` without an attribute is just a per-instance ``Event``.
    ``Signal("title")`` additionally installs a ``title`` property whose
    setter emits the new value on the instance event.

    ``mode`` controls duplicate emissions: ``"always"`` emits every assignment,
    ``"unique"`` drops consecutive emissions with an identical payload.
    """

    __slots__ = ("attribute", "mode", "conections")

    def __init__(
        self, name: str | None = None, mode: Literal["always", "unique"] = "always"
    ) -> None:
        self.attribute = name
        self.mode = mode
        self.conections: list[Callable[T, Any]] = []

    def __set_name__(self, owner: type, name: str) -> None:
        super().__set_name__(owner, name)
        if self.attribute is None:
            return

        attr = self.attribute
        priv_attr = "_" + attr

        def getter(s: object) -> Any:
            return getattr(s, priv_attr)

        def setter(s: object, new: Any) -> None:
            setattr(s, priv_attr, new)
            getattr(s, name).emit(new)

        setattr(owner, attr, property(getter, setter))

    def create(self, instance: Any) -> Event[T]:
        event = Event[T]()
        for item in self.conections:
            event.connect(item)
        return Remember(event) if self.mode == "unique" else event

    def connect[R](self, slot: Callable[T, R]) -> Callable[T, R]:
        self.conections.append(slot)
        return slot


__all__ = ["Signal"]
