"""Class decorators that apply descriptor processing."""

from dataclasses import dataclass
from typing import Any, dataclass_transform

from ..core import before_init
from .base import collect_descriptors

_APPLIED = "__descriptors_applied__"
_MISSING = object()


def apply_descriptors[T](cls: type[T]) -> type[T]:
    """Wire every :class:`Descriptor` declared on ``cls`` (and bases)."""

    if vars(cls).get(_APPLIED, False):
        return cls

    descriptors = collect_descriptors(cls)

    if not descriptors:
        setattr(cls, _APPLIED, True)
        return cls

    # Give each descriptor a chance to install generated members.
    for descriptor in descriptors.values():
        descriptor.prepare_class(cls)

    def initialize(self: Any) -> None:
        for name, descriptor in descriptors.items():
            # Avoid re-initializing inherited declarations already materialized.
            if getattr(self, name, _MISSING) is descriptor:
                setattr(self, name, descriptor.create(self))

    before_init(initialize)(cls)

    setattr(cls, _APPLIED, True)
    return cls


def declarative[T](cls: type[T]) -> type[T]:
    """Process every descriptor declared on a plain class."""

    return apply_descriptors(cls)


@dataclass_transform()
def declarative_dataclass[T](cls: type[T]) -> type[T]:
    """Process every descriptor declared on a regular dataclass."""

    return apply_descriptors(dataclass(cls))


__all__ = ["apply_descriptors", "declarative", "declarative_dataclass"]
