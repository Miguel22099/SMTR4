from collections.abc import Callable
from functools import wraps
from typing import Concatenate

from ..definitions import Action


class Event[**P]:
    def __init__(self) -> None:
        self._listeners: list[Action[P]] = []

    def connect(self, listener: Action[P]) -> None:
        self._listeners.append(listener)

    def connect_cast[S](
        self, listener: Action[[S]], converter: Callable[P, S]
    ) -> Action[P]:

        def cast(*args: P.args, **kwargs: P.kwargs) -> None:
            data = converter(*args, **kwargs)
            listener(data)

        self.connect(cast)
        return cast

    def disconnect(self, slot: Action[P]) -> None:
        try:
            self._listeners.remove(slot)
        except ValueError:
            ...

    def disconnect_all(self) -> None:
        self._listeners.clear()

    def emit(self, *args: P.args, **kwargs: P.kwargs) -> None:
        for listener in self._listeners[:]:
            listener(*args, **kwargs)


class SimpleEvent[T]:
    def __init__(self) -> None:
        self._listeners: list[Action[T]] = []

    def connect(self, listener: Action[T]) -> None:
        self._listeners.append(listener)

    def emit(self, val: T) -> None:
        for listener in self._listeners[:]:
            listener(val)

    def trigger[**P, S](
        self, func: Callable[Concatenate[T, P], S]
    ) -> Callable[Concatenate[T, P], S]:
        @wraps(func)
        def emiter(s: T, *args: P.args, **kwargs: P.kwargs) -> S:
            val = func(s, *args, **kwargs)
            self.emit(s)
            return val

        return emiter

    def disconnect(self, slot: Action[T]) -> None:
        try:
            self._listeners.remove(slot)
        except ValueError:
            ...


__all__ = ["Event", "SimpleEvent"]
