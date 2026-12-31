"""Descriptor base type."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, overload


class Descriptor[T = Any](ABC):
    """Base class for class-body declarations that materialize per instance.

    A subclass implements :meth:`create`; accessing the attribute on a class
    returns the descriptor itself, while accessing it on an instance lazily
    creates and caches the value in the instance dictionary.
    """

    __slots__ = ("name",)

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name

    @abstractmethod
    def create(self, instance: Any) -> Any: ...

    @overload
    def __get__(self, instance: None, owner: type) -> Descriptor[T]: ...

    @overload
    def __get__(self, instance: Any, owner: type | None = None) -> T: ...

    def __get__(self, instance: Any, owner: type | None = None) -> Any:
        if instance is None:
            return self

        try:
            return instance.__dict__[self.name]
        except KeyError:
            value = self.create(instance)
            instance.__dict__[self.name] = value
            return value


__all__ = ["Descriptor"]
