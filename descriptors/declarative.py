"""Declarative base class that materializes descriptors per instance."""

from .base import Descriptor


class Declarative:
    """Base class for objects with class-body ``Descriptor`` declarations.

    Descriptors are collected across the MRO (later definitions win and plain
    attributes hide inherited descriptors) and created for each instance on
    initialization.
    """

    def __init__(self) -> None:
        for name, descriptor in self._descriptors.items():
            setattr(self, name, descriptor.create(self))

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()

        descriptors: dict[str, Descriptor] = {}

        for base in reversed(cls.__mro__):
            for name, value in vars(base).items():
                if isinstance(value, Descriptor):
                    descriptors[name] = value
                else:
                    descriptors.pop(name, None)

        cls._descriptors = descriptors


__all__ = ["Declarative"]
