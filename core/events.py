"""Typed event and multicast primitives."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from functools import wraps
from typing import Concatenate, cast, overload

from ..definitions import Action

type EventMessage[T, **R = []] = Holder[T] | Transaction[T, R]


@dataclass(slots=True, frozen=True)
class Transaction[T, **R = []]:
    """Emitted value paired with a reply callback.

    Listeners can call ``respond`` to answer back to whoever emitted the
    transaction (request/response over an event).
    """

    value: T
    respond: Action[R]


@dataclass(slots=True, frozen=True)
class Holder[T]:
    """Plain envelope around an emitted value.

    ``MessageEvent`` uses it for fire-and-forget emissions, so listeners always
    receive a uniform package (``Holder`` or ``Transaction``).
    """

    value: T


@dataclass(eq=False)
class MessageEvent[T, **R = []]:
    """Event whose listeners receive a package (``Holder``/``Transaction``).

    ``emit`` sends a value (or a tuple when several values are given); use
    ``transact`` when listeners must be able to respond.
    """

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
        """Emit a ``Transaction`` so listeners can respond through ``answer``."""
        package = Transaction(value, answer)
        for listener in self._listeners[:]:
            listener(package)


@dataclass(eq=False)
class Event[**P = []]:
    """Typed multicast callback.

    Listeners receive exactly the positional/keyword arguments passed to
    ``emit``. ``connect_cast`` lets a listener subscribe to a narrower type by
    converting the emitted arguments first.
    """

    _listeners: list[Action[P]] = field(init=False, default_factory=list)

    def connect(self, listener: Action[P]) -> None:
        self._listeners.append(listener)

    def connect_cast[S](
        self, listener: Action[[S]], converter: Callable[P, S]
    ) -> Action[P]:
        """Subscribe ``listener`` receiving ``converter(*args, **kwargs)``.

        Returns the wrapper that was connected so it can be disconnected later.
        """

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


@dataclass(eq=False)
class SimpleEvent[T]:
    """Single-value event with a ``trigger`` helper.

    Decorating a method with ``@event.trigger`` emits the instance (``self``)
    every time the method runs, which is handy to broadcast "this changed"
    signals.
    """

    _listeners: list[Action[T]] = field(init=False, default_factory=list)

    def connect(self, listener: Action[T]) -> None:
        self._listeners.append(listener)

    def emit(self, val: T) -> None:
        for listener in self._listeners[:]:
            listener(val)

    def trigger[**P, S](
        self, func: Callable[Concatenate[T, P], S]
    ) -> Callable[Concatenate[T, P], S]:
        """Decorator: emit ``self`` after every successful call to ``func``."""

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
