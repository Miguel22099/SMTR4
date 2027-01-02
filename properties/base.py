"""Typed attribute descriptor base."""

from typing import TYPE_CHECKING, Self, overload

if TYPE_CHECKING:
    from .mixed import Mixed


class Property[T]:
    """Data descriptor that stores a typed value in ``instance.__dict__``.

    Accessing the attribute on a class returns the descriptor itself; accessing
    it on an instance returns the stored value or raises ``RuntimeError`` when
    it has not been initialized.

    Subclasses customize behavior by overriding :meth:`getter` and
    :meth:`setter`; ``__set__`` stores whatever :meth:`setter` returns. Two
    descriptors can be combined with ``|`` to chain their setters.
    """

    def __init__(self, type: type[T]) -> None:
        self.type = type

    def __or__(self, other: object) -> "Mixed[T]":
        from .mixed import Mixed

        if not isinstance(other, Property):
            return NotImplemented
        return Mixed.combine(self, other)

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name

    def __set__(self, instance: object, value: T) -> None:
        instance.__dict__[self.name] = self.setter(instance, value)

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

    def setter(self, instance: object, value: T) -> T:
        """Validate/transform ``value`` and return the value to store."""
        return value


__all__ = ["Property"]
