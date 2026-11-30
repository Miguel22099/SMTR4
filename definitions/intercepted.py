from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, dataclass_transform

from ..core.events import Event


@dataclass_transform()
@dataclass
class Intercepted(ABC):
    _attribute_changed: Event[str, Any] = field(
        init=False, repr=False, compare=False, default_factory=Event
    )

    @property
    def attibute_changed(self) -> Event[str, Any]:
        return self._attribute_changed

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        dataclass(cls)

    @abstractmethod
    def __intercepted__(self) -> tuple[str, ...]: ...

    def __setattr__(self, name: str, value: Any, /) -> None:
        super().__setattr__(name, value)
        if name in self.__intercepted__():
            self.attibute_changed.emit(name, value)


__all__ = ["Intercepted"]
