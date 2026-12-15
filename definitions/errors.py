"""Domain-level exception types."""


class IllegalExpression(Exception):
    """Raised when a value cannot be interpreted as a valid expression."""


__all__ = ["IllegalExpression"]
