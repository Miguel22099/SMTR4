"""Application bootstrap: QApplication, main window and screen navigation."""

from collections.abc import Callable
from typing import Any, Literal, overload

from PySide6.QtWidgets import QApplication

from ..definitions import Singleton
from .widgets import MainWindow, QWidget, ScreenManager


class Application(Singleton):
    """Owns the ``QApplication``, the main window and the screen manager."""

    _running: bool = False

    def __init__(self) -> None:
        self._app = QApplication()
        self._screenManager = ScreenManager()
        self._mainWindow = MainWindow().withCentralWidget(self._screenManager)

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
            self._screenManager.addScreen(w)
            return func

        return wrapper

    def mainScreenSetup(
        self, func: Callable[[MainWindow], Any]
    ) -> Callable[[MainWindow], Any]:
        """Run ``func`` against the main window to configure it."""

        func(self._mainWindow)
        return func

    def run(self) -> None:
        """Show the main window and enter the Qt event loop."""
        self._running = True
        self._mainWindow.show()
        self._app.exec()

    def goTo(self, index: int) -> None:
        """Navigate to the screen at ``index``."""

        self._screenManager.setIndex(index)

    def nextScreen(self) -> None:
        """Advance to the next screen."""

        self._screenManager.nextScreen()

    def prevScreen(self) -> None:
        """Go back to the previous screen."""

        self._screenManager.prevScreen()

    def restart(self) -> None:
        if not self._running:
            raise RuntimeError("Use 'run' before a restart")

        self._screenManager = ScreenManager(*self._screenManager._screens)
        self._mainWindow.destroy()
        self._mainWindow.setCentralWidget(self._screenManager)
        self._mainWindow.show()


__all__ = ["Application"]
