from collections.abc import Callable
from dataclasses import dataclass
from functools import wraps
from types import TracebackType
from typing import Any, dataclass_transform

from ..definitions import Action, EventEmiter, Null, SupportsComparison
from .converters import Interval
from .decorators import before_init
from .events import Event


class StateVar[S]:
    """Observable value: every assignment notifies all connected listeners with the new value."""

    def __init__(self, value: S) -> None:
        super().__init__()
        self._value = self._coerce_in(value)
        self._listeners: list[Action[S]] = []
        self._derivated: list[Action[S]] = []

    def __str__(self) -> str:
        return repr(self.value)

    def __repr__(self) -> str:
        return f"StateVar: {repr(self.value)}"

    @property
    def value(self) -> S:
        return self._value

    @value.setter
    def value(self, new: S):
        # Coerce on every assignment so subclasses (e.g. ``IntervalStateVar``)
        # enforce their constraints no matter the entry point.
        self._value = self._coerce_in(new)
        self.emit(self._value)

    def emit(self, value: S) -> None:
        for listener in self._listeners[:]:
            listener(value)

    def set_value(self, val: S):
        self.value = val

    def _coerce_in(self, val: S) -> S:
        return val

    def connect(self, slot: Action[S]) -> None:
        self._listeners.append(slot)

    def derivated_state[R](self, converter: Callable[[S], R]) -> "StateVar[R]":
        new = StateVar(converter(self.value))

        def func(val: S) -> None:
            new.set_value(converter(val))

        self.connect(func)
        self._derivated.append(func)
        return new

    def disconnect(self, slot: Action[S]) -> None:
        try:
            self._listeners.remove(slot)
        except ValueError:
            ...

    def disconnect_all(self) -> None:
        """Clears all conections, does not affect created derivated state"""
        self._listeners.clear()
        self._listeners.extend(self._derivated)


class IntervalStateVar[S: SupportsComparison](StateVar[S]):
    """StateVar that clamps every assigned value into ``[min, max]``."""

    def __init__(self, value: S, min: S, max: S) -> None:
        # Set the interval first: ``StateVar.__init__`` coerces the initial
        # value through ``_coerce_in``, which needs ``self._interval``.
        self._interval = Interval(min, max)
        super().__init__(value)

    def _coerce_in(self, val: S) -> S:
        return self._interval.fit_interval(val)


class StateVarTuple[*TS](StateVar[tuple[*TS]]):
    """StateVar whose value is a tuple; ``set_values`` assigns all slots at once."""

    def __init__(self, *value: *TS) -> None:
        super().__init__(value)

    def set_values(self, *val: *TS):
        return super().set_value(val)


class ComputedState[S](StateVar[S]):
    """State derived from other observable states.

    The value is recomputed with ``converter`` every time any of the source
    states emits, so it always mirrors their current contents.
    """

    def __init__[*TS](self, *vars: *TS, converter: Callable[[*TS], S]) -> None:
        def compute() -> S:
            return converter(*vars)

        super().__init__(compute())
        for var in vars:
            if isinstance(var, EventEmiter):

                def bind(*_: Any) -> None:
                    self.set_value(compute())

                var.connect(bind)


class ChainedState[S](StateVar[S]):
    """Re-publishes its current value whenever any dependency emits.

    Useful to forward an unchanged value into a different part of the graph
    without recomputing anything.
    """

    def __init__(self, *dependants: EventEmiter[Any], value: S) -> None:
        super().__init__(value)
        for item in dependants:
            item.connect(lambda _: self.emit(self.value))


class Remember:
    """Wraps an event and drops consecutive emissions with identical payloads.

    Usage: ``event = Remember(event)``. The returned object is the same event
    with a deduplicating ``emit``; the first call always goes through.
    """

    def __new__[S: EventEmiter[Any]](cls, event: S) -> S:
        last = Null
        _emitter = event.emit

        @wraps(event.emit)
        def emitter(*args: Any, **kwargs: Any) -> None:
            nonlocal last
            nonlocal _emitter
            current = (args, kwargs)
            if current == last:
                return
            last = current
            _emitter(*args, **kwargs)

        event.emit = emitter
        return event


class StatusHolder[S]:
    """Plain mutable container that stores a value without notifying anyone."""

    __slots__ = ["value"]

    def __init__(self, value: S) -> None:
        self.value = value

    def write(self, new: S) -> None:
        self.value = new


def _silence(*_args: Any, **_kwargs: Any) -> None: ...


class SilencedSignal:
    """Context manager that temporarily silences an event.

    While inside the ``with`` block the event's ``emit`` becomes a no-op; the
    original emitter is restored on exit, even if an exception is raised.
    """

    def __init__(self, event: EventEmiter[Any]) -> None:
        self._event = event
        self._ev = self._event.emit

    def __enter__(self):
        self._event.emit = _silence

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self._event.emit = self._ev


class Signal[**P]:
    """Declares the event that fires when the attribute named ``name`` changes.

    Used together with :func:`Mutable` / :func:`MutableDataclass`::

        @MutableDataclass
        class Book:
            titleChanged = Signal[str]("title")
            title: str

    Each instance exposes ``self.<declaration name>`` as a real ``Event``,
    while the value lives in the regular dataclass field (``title``).
    """

    def __init__(self, name: str | None = None) -> None:
        self.name = name

    def connect(self, slot: Callable[P, Any]):
        raise RuntimeError("Signal is a descriptor, use the instance event instead")

    def emit(self, *args: P.args, **kwargs: P.kwargs):
        raise RuntimeError("Signal is a descriptor, use the instance event instead")

    def disconnect(self, slot: Callable[P, Any]):
        raise RuntimeError("Signal is a descriptor, use the instance event instead")


def _make_property(signal_name: str, attr_name: str) -> property:
    private_name = f"_{attr_name}"

    def getter(self: Any) -> Any:
        return getattr(self, private_name)

    def setter(self: Any, new: Any) -> None:
        setattr(self, private_name, new)
        getattr(self, signal_name).emit(new)

    return property(getter, setter)


def Mutable[T](cls: type[T]) -> type[T]:
    """Turns every ``Signal`` declaration into a change-notifying property."""

    signals: dict[str, Signal[Any]] = {}
    for base in reversed(cls.__mro__):
        for name, val in base.__dict__.items():
            if isinstance(val, Signal):
                signals[name] = val

    if not signals:
        return cls

    for name, signal in signals.items():
        if signal.name is not None:
            setattr(cls, signal.name, _make_property(name, signal.name))

    def init_events(self: Any) -> None:
        for name in signals:
            setattr(self, name, Event())

    before_init(init_events)(cls)
    return cls


@dataclass_transform()
def MutableDataclass[T](cls: type[T]) -> type[T]:
    """Applies :func:`Mutable` on top of a regular dataclass."""

    return Mutable(dataclass(cls))


__all__ = [
    "ChainedState",
    "ComputedState",
    "IntervalStateVar",
    "Mutable",
    "MutableDataclass",
    "Remember",
    "Signal",
    "SilencedSignal",
    "StateVar",
    "StateVarTuple",
    "StatusHolder",
]
