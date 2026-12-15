"""Descriptor-driven declarative classes.

Declarations declared in the class body (for example :class:`Signal`) are
materialized as per-instance objects by :func:`declarative` and
:func:`declarative_dataclass`.
"""

from .base import Descriptor, collect_descriptors
from .decorators import apply_descriptors, declarative, declarative_dataclass
from .signal import Signal

__all__ = [
    "Descriptor",
    "Signal",
    "apply_descriptors",
    "collect_descriptors",
    "declarative",
    "declarative_dataclass",
]
