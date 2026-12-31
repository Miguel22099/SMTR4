"""Observable state containers."""

from collections.abc import Callable
from functools import wraps
from types import TracebackType
from typing import Any, overload

from ..definitions import Action, EventEmiter, Null, Observable, SupportsComparison
from .converters import Interval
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
        """Return a new state that mirrors this one through ``converter``."""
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
    states emits, so it always mirrors their current contents. ``converter``
    receives the current *values* of the sources, in the order they were given.
    """

    def __init__(
        self,
        *vars: Observable[Any],
        converter: Callable[..., S],
    ) -> None:
        for position, var in enumerate(vars, start=1):
            if not isinstance(var, Observable):
                raise TypeError(
                    f"El argumento {position} de ComputedState "
                    + f"({type(var).__name__!r}) no es observable: "
                    + "se esperaba un estado con ``value``, ``connect`` y "
                    + "``disconnect``."
                )

        self._bindings: list[tuple[Observable[Any], Callable[[Any], None]]] = []

        def compute() -> S:
            return converter(*(var.value for var in vars))

        super().__init__(compute())

        for source in vars:
            # A dedicated closure per source so ``dispose`` can disconnect each
            # binding individually and only once.
            def bind(_value: Any) -> None:
                self.set_value(compute())

            source.connect(bind)
            self._bindings.append((source, bind))

    def dispose(self) -> None:
        """Detaches every listener this state registered on its sources.

        After ``dispose`` the source emissions no longer update this state. The
        call is idempotent: calling it again is a no-op.
        """
        bindings, self._bindings = self._bindings, []

        for source, bind in bindings:
            source.disconnect(bind)


class ChainedState[S](StateVar[S]):
    """Re-publishes its current value whenever any dependency emits.

    Useful to forward an unchanged value into a different part of the graph
    without recomputing anything.
    """

    def __init__(self, *dependants: EventEmiter[...], value: S) -> None:
        super().__init__(value)
        for item in dependants:
            item.connect(lambda _: self.emit(self.value))  # pyright: ignore[ reportUnknownArgumentType, reportUnknownLambdaType]


@overload
def Remember[**P](event: Event[P]) -> Event[P]: ...


@overload
def Remember[S: EventEmiter[...]](event: S) -> S: ...


def Remember(event: Any) -> Any:
    """Wraps an event and drops consecutive emissions with identical payloads.

    Usage: ``event = Remember(event)``. The returned object is the same event
    with a deduplicating ``emit``; the first call always goes through.
    """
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

    def __init__(self, event: EventEmiter[...]) -> None:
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


__all__ = [
    "ChainedState",
    "ComputedState",
    "IntervalStateVar",
    "Remember",
    "SilencedSignal",
    "StateVar",
    "StateVarTuple",
    "StatusHolder",
]
