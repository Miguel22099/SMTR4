"""Core Qt helpers: fonts, styles, stretches and properties."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Concatenate, TypeVar, cast

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QSizePolicy, QWidget

from ..core.decorators import partial_frozen
from .protocols import ObjectProperty as o_property

W = TypeVar("W", bound=QWidget)


def _object_property_factory[**P, L: QWidget](
    func: Callable[Concatenate[L, P], L],
) -> Callable[P, o_property]:
    return cast(Callable[P, o_property], partial_frozen(func))


def ignore_args_exec[**P, R](
    func: Callable[P, R], *args: P.args, **kwargs: P.kwargs
) -> Callable[..., R]:
    """Bind ``args``/``kwargs`` to ``func`` and ignore any runtime arguments."""

    def wrapper(*_args: Any, **_kwargs: Any) -> R:
        return func(*args, **kwargs)

    return wrapper


class Font(QFont):
    """Convenience ``QFont`` built from family, size and a bold flag in one call."""

    def __init__(self, family: str, size: int = 11, bold: bool = False) -> None:
        super().__init__()
        self.setBold(bold)
        self.setFamily(family)
        self.setPointSize(size)


class Styles(StrEnum):
    """Application-wide stylesheet fragments; ``apply`` merges them onto the app."""

    Bottom_Bar_Button = """
            BottomBarButton {
                background-color: transparent;
                border: none;
                border-radius: 0px;
                padding: 8px 9px;
            }

            BottomBarButton:hover {
                background-color: rgba(128, 128, 128, 35);
            }

            BottomBarButton:pressed {
                background-color: rgba(128, 128, 128, 65);
            }
        """

    @classmethod
    def apply(cls, app: QApplication) -> None:
        """Install the combined stylesheet of every style on ``app``."""
        app.setStyleSheet("\n".join(style.value for style in cls))


@dataclass(frozen=True, slots=True)
class Stretch:
    """Layout marker that expands by ``val`` (maps to ``addStretch``)."""

    val: int = 1


class ObjectProperty:
    """Ready-made widget transformers usable with ``withProperties``.

    Each factory has the shape ``(widget, *args) -> widget`` so the generated
    properties can be listed on a widget class and applied at construction.
    """

    class SizeProperty:
        """Widget transformers for size policy and maximum dimensions."""

        @staticmethod
        @_object_property_factory
        def SizePolicy(
            w: W, hPolicy: QSizePolicy.Policy, vPolicy: QSizePolicy.Policy
        ) -> W:
            w.setSizePolicy(hPolicy, vPolicy)
            return w

        @staticmethod
        @_object_property_factory
        def MaximumSize(w: W, width: int | None = None, height: int | None = None) -> W:
            if width is not None:
                w.setMaximumWidth(width)
            if height is not None:
                w.setMaximumHeight(height)
            return w

    class Appareance:
        """Widget transformers for visual appearance."""

        @staticmethod
        @_object_property_factory
        def ContentMargins(
            w: W, left: int = 0, right: int = 0, top: int = 0, bottom: int = 0
        ) -> W:
            w.setContentsMargins(left, right, top, bottom)
            return w


__all__ = [
    "Font",
    "ObjectProperty",
    "Stretch",
    "Styles",
    "ignore_args_exec",
]
