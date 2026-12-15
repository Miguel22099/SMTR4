"""Descriptor base type and MRO-aware collection."""

from abc import ABC, abstractmethod
from typing import Any

from ..core import Event


class Descriptor(ABC):
    """Base class for class-body declarations that materialize per instance.

    A subclass is expected to implement :meth:`create`, which returns the
    per-instance value, and may override :meth:`prepare_class` to install
    generated members on the owner class before any instance exists.
    """

    __slots__ = ("declared_on", "name")

    def __init__(self) -> None:
        self.declared_on: type | None = None
        self.name: str = ""

        # Cooperative: in a mixed MRO (e.g. ``Signal`` also derives from the
        # ``Event`` dataclass) this runs the next ``__init__``, which
        # initializes inherited dataclass state.
        super().__init__()

    def __set_name__(self, owner: type, name: str) -> None:
        self.declared_on = owner
        self.name = name

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()

        def _useless(*_args: Any, **_kwargs: Any) -> None:
            raise RuntimeError("This is a descriptor. Use the instance object instead.")

        # A descriptor declared in the class body is not the instance object:
        # calling event/protocol methods on the class-level declaration must
        # fail loudly instead of silently mutating shared state.
        for base in Event.__mro__:
            for name, value in vars(base).items():
                if (
                    callable(value)
                    and not name.startswith("_")
                    and name not in cls.__dict__
                ):
                    setattr(cls, name, _useless)

    def prepare_class(self, cls: type) -> None: ...

    @abstractmethod
    def create(self, instance: Any, /) -> Any: ...


def collect_descriptors(cls: type) -> dict[str, Descriptor]:
    """Collect descriptor declarations honoring MRO overrides.

    Later definitions win; a non-descriptor attribute in a subclass hides the
    inherited descriptor of the same name.
    """

    descriptors: dict[str, Descriptor] = {}

    for base in reversed(cls.__mro__):
        for name, value in vars(base).items():
            if isinstance(value, Descriptor):
                descriptors[name] = value
            else:
                descriptors.pop(name, None)

    return descriptors


__all__ = ["Descriptor", "collect_descriptors"]
