"""Validated per-instance state descriptor."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, overload

from .base import Descriptor


class State[T = None](Descriptor[T]):
    """Descriptor holding a value created lazily and optionally validated.

    On first access it materializes ``default`` (or calls ``default_factory``);
    assigning through the descriptor runs ``validator`` and raises
    ``ValueError`` when it rejects the value.
    """

    __slots__ = ("default", "validator", "default_factory")

    def __init__(
        self,
        default: T = None,
        *,
        validator: Callable[[T], bool] | None = None,
        default_factory: Callable[[], T] | None = None,
    ) -> None:
        if default is not None and default_factory is not None:
            raise ValueError("choose default or default_factory")
        super().__init__()
        self.default = default
        self.default_factory = default_factory
        self.validator = validator

    def create(self, instance: Any) -> T:
        return self.default if self.default_factory is None else self.default_factory()

    def __set__(self, instance: Any, value: T) -> None:
        if self.validator is not None and not self.validator(value):
            raise ValueError(f"Invalid value: {value}")

        instance.__dict__[self.name] = value

    @overload
    def __get__(self, instance: None, owner: type) -> State[T]: ...

    @overload
    def __get__(self, instance: Any, owner: type | None = None) -> T: ...

    def __get__(self, instance: Any, owner: type | None = None) -> T | State[T]:
        if instance is None:
            return self

        if self.name not in instance.__dict__:
            instance.__dict__[self.name] = self.create(instance)

        return instance.__dict__[self.name]


__all__ = ["State"]
