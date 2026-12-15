"""Application bootstrap: QApplication, main window and screen navigation."""

from collections.abc import Callable
from typing import Any, Literal, overload

from PySide6.QtWidgets import QApplication

from ..definitions import Singleton
from .widgets import MainWindow, QWidget, ScreenManager


class Application(Singleton):
    """Owns the ``QApplication``, the main window and the screen manager."""

    def __init__(self) -> None:
        self.__app = QApplication()
        self.__mainWindow = MainWindow()
        self.__screenManager = ScreenManager()

    @overload
    def screen(
        self, *, lazy: Literal[False] = ..., name: None | str = ...
    ) -> Callable[[Callable[[], QWidget]], Callable[[], QWidget]]: ...

    @overload
    def screen(
        self, *, lazy: Literal[True], name: None = ...
    ) -> Callable[[Callable[[], QWidget]], Callable[[], QWidget]]: ...

    def screen(
        self, *, lazy: bool = False, name: str | None = None
    ) -> Callable[[Callable[[], QWidget]], Callable[[], QWidget]]:
        """Register a screen from a factory, optionally lazy and named."""

        def wrapper(func: Callable[[], QWidget]) -> Callable[[], QWidget]:
            w = func if lazy else func()
            if name is not None and isinstance(w, QWidget):
                w.setObjectName(name)
            self.__screenManager.addScreen(w)
            return func

        return wrapper

    def mainScreenSetup(
        self, func: Callable[[MainWindow], Any]
    ) -> Callable[[MainWindow], Any]:
        """Run ``func`` against the main window to configure it."""

        func(self.__mainWindow)
        return func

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
