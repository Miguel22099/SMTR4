"""Structural typing protocols used across the package."""

from typing import Any, Protocol, Self, overload, runtime_checkable

from .aliases import Action


@runtime_checkable
class EventEmiter[**P](Protocol):
    """Anything that can be subscribed to and has a replaceable ``emit``."""

    def connect(self, listener: Action[P], /) -> None: ...

    @property
    def emit(self) -> Action[P]: ...

    @emit.setter
    def emit(self, value: Action[P]) -> None: ...


@runtime_checkable
class HasValue[T = object](Protocol):
    """Structural type for objects exposing a ``value`` attribute."""

    value: T


@runtime_checkable
class Observable[T](Protocol):
    """A value holder whose listeners are notified when the value changes.

    Unlike :class:`EventEmiter`, this guarantees the object also exposes the
    current ``value`` and can detach a listener, which is what derived states
    need to read their sources and to clean themselves up.
    """

    @property
    def value(self) -> T: ...

    @value.setter
    def value(self, new: T) -> None: ...

    def connect(self, listener: Action[T], /) -> None: ...

    def disconnect(self, listener: Action[T], /) -> None: ...


@runtime_checkable
class SupportsJsonTransform(Protocol):
    """Round-trip JSON (de)serialisation contract."""

    def to_json(self) -> dict[str, Any]: ...

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Self: ...


class HasId(Protocol):
    """Structural type for persisted entities keyed by an integer ``id``."""

    id: int


@runtime_checkable
class SupportsComparison(Protocol):
    """Types usable as interval bounds (equality plus ordering)."""

    def __eq__(self, value: Any, /) -> bool: ...
    def __gt__(self, value: Any, /) -> bool: ...
    def __lt__(self, value: Any, /) -> bool: ...


class FunctionWithExtras[**P, R](Protocol):
    """Callable that behaves like a regular function but may carry extra attrs."""

    @overload
    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R: ...
    @overload
    def __call__(self, *args: Any, **kwargs: Any) -> R: ...


__all__ = [
    "EventEmiter",
    "FunctionWithExtras",
    "HasId",
    "HasValue",
    "Observable",
    "SupportsComparison",
    "SupportsJsonTransform",
]
