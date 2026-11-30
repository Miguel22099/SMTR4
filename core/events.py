from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from functools import wraps
from typing import Concatenate, cast, overload

from ..definitions import Action

type EventMessage[T, **R = []] = Holder[T] | Transaction[T, R]


@dataclass(slots=True, frozen=True)
class Transaction[T, **R = []]:
    value: T
    respond: Action[R]


@dataclass(slots=True, frozen=True)
class Holder[T]:
    value: T


@dataclass(slots=True, frozen=True)
class MessageEvent[T, **R = []]:
    _listeners: list[Action[EventMessage[T, R]]] = field(
        init=False, default_factory=list
    )

    def connect(self, listener: Action[EventMessage[T, R]]) -> None:
        self._listeners.append(listener)

    def disconnect(self, slot: Action[EventMessage[T, R]]) -> None:
        try:
            self._listeners.remove(slot)
        except ValueError:
            ...

    def disconnect_all(self) -> None:
        self._listeners.clear()

    @overload
    def emit(self, value: T, /) -> None: ...
    @overload
    def emit[*Ts](self: MessageEvent[tuple[*Ts], R], *values: *Ts) -> None: ...
    def emit(self, *values: object) -> None:
        value: object = values[0] if len(values) == 1 else tuple(values)
        package = cast("EventMessage[T, R]", Holder(value))
        for listener in self._listeners[:]:
            listener(package)

    def transact(self, value: T, answer: Action[R]) -> None:
        package = Transaction(value, answer)
        for listener in self._listeners[:]:
            listener(package)


@dataclass(slots=True, frozen=True)
class Event[**P]:
    _listeners: list[Action[P]] = field(init=False, default_factory=list)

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


@dataclass(slots=True, frozen=True)
class SimpleEvent[T]:
    _listeners: list[Action[T]] = field(init=False, default_factory=list)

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


__all__ = ["Event", "MessageEvent", "SimpleEvent", "Transaction", "Holder"]
