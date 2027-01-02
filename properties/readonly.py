from ..definitions import IllegalExpression
from .base import Property


class Readonly[T](Property[T]):
    """Property that can be assigned only once per instance."""

    def setter(self, instance: object, value: T) -> T:
        if self.name in instance.__dict__:
            raise IllegalExpression("This is a read-only attribute")
        return value
