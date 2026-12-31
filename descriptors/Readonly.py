from .base import Property


class Readonly[T](Property[T]):
    """Property that can be assigned only once per instance."""

    def __set__(self, instance: object, value: T) -> None:
        if self.name in instance.__dict__:
            raise RuntimeError("This is a read-only attribute")
        super().__set__(instance, value)
