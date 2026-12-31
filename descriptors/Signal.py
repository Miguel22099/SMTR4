from collections.abc import Callable
from typing import Any

from ..core import Event
from .base import Property


class Signal[T](Property[T]):
    """Observable property that emits its new value on every assignment.

    Each instance lazily creates its own :class:`~SMTR4.core.events.Event` the
    first time the property is set; callbacks registered with :meth:`subscribe`
    are connected to that event.
    """

    def __init__(self, type: type[T]) -> None:
        self._subscriptions: list[Callable[[T], Any]] = []

    def __set_name__(self, owner: type, name: str) -> None:
        super().__set_name__(owner, name)
        self._event_name = f"_event_{name}"

    def __set__(self, instance: object, value: T) -> None:
        super().__set__(instance, value)
        if self._event_name not in instance.__dict__:
            event = Event[T]()

            for slot in self._subscriptions:
                event.connect(slot)

            instance.__dict__[self._event_name] = event

        instance.__dict__[self._event_name].emit(value)

    def subscribe[R](self, func: Callable[[T], R]) -> Callable[[T], R]:
        """Register ``func`` to receive emitted values; returns it as a decorator."""
        self._subscriptions.append(func)
        return func


__all__ = ["Signal"]
