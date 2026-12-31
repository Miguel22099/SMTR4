"""Typed attribute descriptor base."""

from typing import Self, overload


class Property[T]:
    """Data descriptor that stores a typed value in ``instance.__dict__``.

    Accessing the attribute on a class returns the descriptor itself; accessing
    it on an instance returns the stored value or raises ``RuntimeError`` when
    it has not been initialized.
    """

    def __init__(self, type: type[T]) -> None: ...

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name

    def __set__(self, instance: object, value: T) -> None:
        instance.__dict__[self.name] = value

    @overload
    def __get__(self, instance: None, owner: type) -> Self: ...

    @overload
    def __get__(self, instance: object, owner: type | None = None) -> T: ...

    def __get__(self, instance: object, owner: type | None = None) -> T | Self:
        if instance is None:
            return self

        if self.name not in instance.__dict__:
            raise RuntimeError("This attribute is not initialized")

        return self.getter(instance)

    def getter(self, instance: object) -> T:
        """Return the value stored for ``instance``."""
        return instance.__dict__[self.name]


__all__ = ["Property"]
