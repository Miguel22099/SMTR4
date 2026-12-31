"""Descriptor-driven declarative classes.

Declarations declared in the class body (for example :class:`Signal`) are
materialized as per-instance objects by :class:`Declarative`.
"""

from .base import Descriptor
from .declarative import Declarative
from .signal import Signal
from .validation import State

__all__ = ["Declarative", "Descriptor", "Signal", "State"]
