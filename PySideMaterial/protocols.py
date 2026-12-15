"""Structural protocols for widgets and events."""

from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable

from PySide6.QtWidgets import QWidget

from ..definitions import Action


@runtime_checkable
class Subscribable[**P](Protocol):
    """Anything exposing a Qt-style ``connect`` subscription."""

    def connect(self, listener: Action[P], /) -> Any: ...


@runtime_checkable
class EventEmiter[**P](Subscribable[P], Protocol):
    """Subscribable that can also fire events through ``emit``."""

    def emit(self, *args: P.args, **kwargs: P.kwargs) -> None: ...


@runtime_checkable
class SupportsIndex(Protocol):
    """Item whose position can be read and changed."""

    index: int

    def setIndex(self, index: int, /) -> None: ...


class SupportsSetText(Protocol):
    """Text-bearing widget (``QLabel``, ``QLineEdit``, ...)."""

    def setText(self, text: str, /) -> None: ...


class SupportsSetChecked(Protocol):
    """Checkable widget that can be toggled programmatically."""

    toggled: Subscribable[bool]

    def setChecked(self, value: bool) -> None: ...


class SupportsStrTextChanged(Protocol):
    """Single-line text widget that reports edits as strings."""

    textChanged: Subscribable[str]


class SupportsRichTextChanged(Protocol):
    """Rich/multi-line text widget; ``textChanged`` carries no payload."""

    textChanged: Subscribable[[]]

    def toPlainText(self) -> str: ...


# A widget transformer: receives the widget, mutates it and returns it so it can
# be chained in property lists (see ``ObjectProperty`` factories).
type ObjectProperty = Callable[[QWidget], QWidget]


__all__ = [
    "EventEmiter",
    "Subscribable",
    "SupportsIndex",
    "SupportsSetChecked",
    "SupportsSetText",
    "SupportsRichTextChanged",
    "SupportsStrTextChanged",
]
