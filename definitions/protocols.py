from typing import Any, Protocol, Self, runtime_checkable

from .aliases import Action


@runtime_checkable
class EventEmiter[**P](Protocol):
    def connect(self, listener: Action[P], /) -> None: ...

    @property
    def emit(self) -> Action[P]: ...

    @emit.setter
    def emit(self, value: Action[P]) -> None: ...


@runtime_checkable
class HasValue[T = object](Protocol):
    value: T


@runtime_checkable
class SupportsJsonTransform(Protocol):
    def to_json(self) -> dict[str, Any]: ...

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Self: ...


class HasId(Protocol):
    id: int


@runtime_checkable
class SupportsComparison(Protocol):
    def __eq__(self, value: Any, /) -> bool: ...
    def __gt__(self, value: Any, /) -> bool: ...
    def __lt__(self, value: Any, /) -> bool: ...


__all__ = [
    "EventEmiter",
    "HasId",
    "HasValue",
    "SupportsComparison",
    "SupportsJsonTransform",
]
