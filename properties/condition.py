from collections.abc import Callable

from .base import Property


class Condition[T](Property[T]):
    def __init__(self, type: type[T], condition: Callable[[T], bool]) -> None:
        super().__init__(type)
        self._condition = condition

    def setter(self, instance: object, value: T) -> T:
        if not self._condition(value):
            raise ValueError(f"{value} is not valid for {self.name} in {instance}")
        return value
