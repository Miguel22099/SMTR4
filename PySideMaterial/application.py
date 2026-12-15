"""Application bootstrap: QApplication, main window and screen navigation."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal, overload

from PySide6.QtWidgets import QApplication

from .widgets import MainWindow, QWidget, ScreenManager


@dataclass(slots=True, frozen=True)
class Application:
    """Owns the ``QApplication``, the main window and the screen manager."""

    __app: QApplication = field(init=False, default_factory=QApplication)
    __mainWindow: MainWindow = field(init=False, default_factory=MainWindow)
    __screenManager: ScreenManager = field(init=False, default_factory=ScreenManager)

    @overload
    def screen(
        self, *, lazy: Literal[False] = ..., name: None | str = ...
    ) -> Callable[[Callable[[], QWidget]], None]: ...

    @overload
    def screen(
        self, *, lazy: Literal[True], name: None = ...
    ) -> Callable[[Callable[[], QWidget]], None]: ...

    def screen(
        self, *, lazy: bool = False, name: str | None = None
    ) -> Callable[[Callable[[], QWidget]], None]:
        """Register a screen from a factory, optionally lazy and named."""

        def wrapper(func: Callable[[], QWidget]) -> None:
            w = func if lazy else func()
            if name is not None and isinstance(w, QWidget):
                w.setObjectName(name)
            self.__screenManager.addScreen(w)

        return wrapper

    def mainScreenSetup(self, func: Callable[[MainWindow], Any]) -> None:
        """Run ``func`` against the main window to configure it."""

        func(self.__mainWindow)

    def run(self) -> None:
        """Show the main window and enter the Qt event loop."""

        self.__mainWindow.show()
        self.__app.exec()

    def goTo(self, index: int) -> None:
        """Navigate to the screen at ``index``."""

        self.__screenManager.setIndex(index)

    def nextScreen(self) -> None:
        """Advance to the next screen."""

        self.__screenManager.nextScreen()

    def prevScreen(self) -> None:
        """Go back to the previous screen."""

        self.__screenManager.prevScreen()


__all__ = ["Application"]
