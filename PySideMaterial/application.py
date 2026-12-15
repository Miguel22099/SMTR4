"""Application bootstrap: QApplication, main window and screen navigation."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from PySide6.QtWidgets import QApplication, QDialog
from shiboken6 import isValid

from ..core.functional import first
from ..definitions import Singleton
from .widgets import MainWindow, QWidget, ScreenManager


@dataclass(frozen=True, slots=True, repr=False, eq=False)
class ApplicationWidget:
    name: str
    widget: Callable[[], QDialog]
    # A dialog with no parent is owned by Python: keeping only a local
    # reference lets shiboken destroy it as soon as ``show`` returns.
    _open: set[QDialog] = field(default_factory=set, init=False, compare=False)

    def _track(self, w: QDialog) -> None:
        self._open.add(w)
        w.finished.connect(lambda _result: self._open.discard(w))
        w.destroyed.connect(lambda *_: self._open.discard(w))

    def show(self) -> None:
        """Open the dialog non-modally and return immediately."""
        w = self.widget()
        self._track(w)
        w.show()

    def exec(self) -> int:
        """Open the dialog modally, blocking until it closes."""
        w = self.widget()
        self._track(w)
        try:
            return w.exec()
        finally:
            self._open.discard(w)


class Application(Singleton):
    """Owns the ``QApplication``, the main window and the screen manager."""

    _running: bool = False

    def __init__(self) -> None:
        self._app = QApplication()
        self._screenManager = ScreenManager()
        self._mainWindow = MainWindow().withCentralWidget(self._screenManager)
        self._dialogs: list[ApplicationWidget] = []

    def screen(
        self, *, lazy: bool = False
    ) -> Callable[[Callable[[], QWidget]], Callable[[], QWidget]]:
        """Register a screen from a factory, optionally lazy.

        A lazy screen reconstructs every time it is shown.
        """

        def wrapper(func: Callable[[], QWidget]) -> Callable[[], QWidget]:
            w = func if lazy else func()
            self._screenManager.addScreen(w)
            return func

        return wrapper

    def dialog(
        self, name: str
    ) -> Callable[[Callable[[], QDialog]], Callable[[], QDialog]]:
        def wrapper(func: Callable[[], QDialog]) -> Callable[[], QDialog]:
            self._dialogs.append(ApplicationWidget(name, func))
            return func

        return wrapper

    def _dialog(self, name: str) -> ApplicationWidget:
        w = first(self._dialogs, lambda x: x.name == name)
        if w is None:
            raise KeyError(
                f"{name} is not a valid widget name, valid: {', '.join(x.name for x in self._dialogs)}"
            )
        return w

    def showDialog(self, name: str) -> Callable[[], None]:
        """Gets the a function capable of show the widget with this name"""
        return self._dialog(name).show

    def execDialog(self, name: str) -> Callable[[], int]:
        """Gets a function that opens the dialog modally and returns its result."""
        return self._dialog(name).exec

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

        screens = self._screenManager.content
        self._screenManager = ScreenManager(*screens)

        for screen in screens:
            if isinstance(screen, QWidget) and isValid(screen):
                screen.setParent(self._screenManager)

        self._mainWindow.destroy()
        self._mainWindow.setCentralWidget(self._screenManager)
        self._mainWindow.show()


__all__ = ["Application"]
