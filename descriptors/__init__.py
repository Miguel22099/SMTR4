"""Descriptor-based properties and signals.

Exposes the typed :class:`Property` descriptor, :class:`Readonly`, and
:class:`Signal` for observable attributes.
"""

from .base import Property
from .Readonly import Readonly
from .Signal import Signal

__all__ = ["Property", "Readonly", "Signal"]
