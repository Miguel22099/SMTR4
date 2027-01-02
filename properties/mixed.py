"""Descriptor that combines the setters of other descriptors with ``|``.

Descriptors compose with the binary OR operator::

    value = Condition(int, lambda v: v >= 0) | Readonly(int) | Signal(int)

Each descriptor's :meth:`~Property.setter` is chained in order, so the value
returned by one is passed to the next. ``Signal`` components are handled as
notifications: the event emits only after every setter in the chain succeeds.
"""

from collections.abc import Callable

from .base import Property
from .signal import Signal


class Mixed[T](Signal[T]):
    """Descriptor chaining the setters of descriptors combined with ``|``."""

    def __init__(self, type: type[T]) -> None:
        super().__init__(type)
        self._setters: list[Callable[[object, T], T]] = []
        self._components: list[Property] = []
        self._observable = False

    def __set_name__(self, owner: type, name: str) -> None:
        super().__set_name__(owner, name)

        for component in self._components:
            component.__set_name__(owner, name)

    def setter(self, instance: object, value: T) -> T:
        for setter in self._setters:
            value = setter(instance, value)
        return value

    @classmethod
    def combine(cls, *descriptors: Property) -> "Mixed":
        """Build a :class:`Mixed` from descriptors combined with ``|``."""
        mixed = cls(descriptors[0].type)

        for descriptor in descriptors:
            if isinstance(descriptor, Mixed):
                mixed._setters.extend(descriptor._setters)
                mixed._subscriptions.extend(descriptor._subscriptions)
                mixed._observable = mixed._observable or descriptor._observable
                mixed._components.extend(descriptor._components)
            elif isinstance(descriptor, Signal):
                mixed._subscriptions.extend(descriptor._subscriptions)
                mixed._observable = True
                mixed._components.append(descriptor)
            elif isinstance(descriptor, Property):
                mixed._setters.append(descriptor.setter)
                mixed._components.append(descriptor)
            else:
                raise TypeError(f"Cannot combine {descriptor!r} with a descriptor")

        return mixed
