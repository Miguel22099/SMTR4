"""Singleton sentinel types such as :data:`Null`."""

from functools import wraps
from typing import Any, Final, Literal, Self

from .aliases import Optional


class Singleton:
    """Base class whose subclasses always resolve to one shared instance."""

    _instance: Optional[Self] = None
    _initialized: bool = False

    def __new__(cls, *args: Any, **kwargs: Any) -> Self:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init_subclass__(cls, **kwargs: Any) -> None:
        init = cls.__init__

        @wraps(init)
        def once_init[**P](self: Self, *args: P.args, **kwargs: P.kwargs) -> None:
            if not cls._initialized:
                cls._initialized = True
                init(self, *args, **kwargs)

        setattr(cls, "__init__", once_init)


class NullType(Singleton):
    """Sentinel class, Null is his unique instance and all instances points to it"""

    def __bool__(self) -> Literal[False]:
        return False

    def __repr__(self) -> str:
        return "Null"


Null: Final = NullType()

type Nullable[T] = T | NullType

__all__ = ["Nullable", "Singleton", "Null", "NullType"]
