from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, dataclass_transform

from .protocols import EventEmiter


@dataclass_transform()
@dataclass
class intercepted(ABC):
    @property
    @abstractmethod
    def attribute_changed(self) -> EventEmiter[str, Any]: ...

    def __init_subclass__(cls) -> None:
        dataclass(cls)

    @abstractmethod
    def __intercepted__(self) -> tuple[str, ...]: ...

    def __setattr__(self, name: str, value: Any, /) -> None:
        super().__setattr__(name, value)
        if name in self.__intercepted__():
            self.attribute_changed.emit(name, value)


__all__ = ["intercepted"]
