from typing import Any, cast

from ..core import safe_convert
from .base import Property


class Cast[T](Property[T]):
    def __init__(self, type: type[T]) -> None:
        super().__init__(type)

    def setter(self, instance: object, value: Any) -> T:
        if (val := safe_convert(self.type, value)) is None:
            raise ValueError(
                f"can't convert {value} in {self.name} of {instance.__qualname__}"
            )

        return cast(T, val)


__all__ = ["Cast"]
