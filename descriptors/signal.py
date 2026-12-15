"""Signal declaration: a per-instance ``Event`` plus optional watched property."""

from typing import Any

from ..core import Event, Remember
from .base import Descriptor


class Signal[**P](Descriptor, Event[P]):
    """Declares an event fired every time the watched attribute changes.

    ``Signal()`` without an attribute is just a per-instance ``Event``.
    ``Signal("title")`` additionally installs a ``title`` property whose
    setter emits the new value on the instance event.

    The watched attribute is exposed as ``attribute`` (not ``name``) to avoid
    clashing with :attr:`Descriptor.name`, which is the descriptor's own name
    as assigned by ``__set_name__``.
    """

    __slots__ = ("attribute", "remember")

    def __init__(self, attribute: str | None = None, remember: bool = True) -> None:
        super().__init__()
        self.attribute = attribute
        self.remember = remember

    def prepare_class(self, cls: type) -> None:
        if self.attribute is None:
            return

        setattr(
            cls,
            self.attribute,
            _make_property(self.name, self.attribute),
        )

    def create(self, instance: Any, /) -> Event[P]:
        return Remember(Event()) if self.remember else Event()


def _make_property(signal_name: str, attribute: str) -> property:
    private_name = f"_{attribute}"

    def getter(self: Any) -> Any:
        return object.__getattribute__(self, private_name)

    def setter(self: Any, new: Any) -> None:
        object.__setattr__(self, private_name, new)
        getattr(self, signal_name).emit(new)

    return property(getter, setter)


__all__ = ["Signal"]
