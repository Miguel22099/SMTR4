"""Application bootstrap: QApplication, main window and composable screens."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, ParamSpec, overload

from PySide6.QtWidgets import QApplication, QStackedWidget, QWidget
from shiboken6 import isValid

from ..definitions import Singleton
from .widgets import MainWindow

P = ParamSpec("P")


class Application(Singleton):
    """Lazily owns the QApplication, the main window and the screen stack.

    Nothing Qt-related is created until a screen is shown, the window is
    configured or the event loop is started, so importing the module (and
    registering ``@Composable`` screens) has no side effects.
    """

    def __init__(self) -> None:
        self._config: Callable[[MainWindow], Any] | None = None
        self._app: QApplication | None = None
        self._window: MainWindow | None = None
        self._stack: QStackedWidget | None = None
        self._temporal: QWidget | None = None
        self._defaultScreen: Callable[[], None] | None = None
        self._resets: list[Callable[[], None]] = []
        self._running = False

    @classmethod
    def instance(cls) -> Application:
        """Return the shared application instance (without creating Qt yet)."""
        return cls()

    # -- window and configuration ---------------------------------------

    @classmethod
    def configure(
        cls, func: Callable[[MainWindow], Any]
    ) -> Callable[[MainWindow], Any]:
        """Decorator: configure the main window when it is first created."""
        cls.instance()._config = func
        return func

    @classmethod
    def mainScreenSetup(
        cls, func: Callable[[MainWindow], Any]
    ) -> Callable[[MainWindow], Any]:
        """Run ``func`` against the main window right now."""
        func(cls.instance().mainWindow)
        return func

    @property
    def app(self) -> QApplication:
        """The ``QApplication``, created on first access."""
        return self._ensure_qt()[0]

    @property
    def mainWindow(self) -> MainWindow:
        """The main window, created on first access."""
        return self._ensure_qt()[1]

    @property
    def stack(self) -> QStackedWidget:
        """The screen stack used as the main window's central widget."""
        return self._ensure_qt()[2]

    def _ensure_qt(self) -> tuple[QApplication, MainWindow, QStackedWidget]:
        if self._app is None:
            existing = QApplication.instance()
            if existing is not None and not isinstance(existing, QApplication):
                raise RuntimeError("A non-GUI QCoreApplication is already running")
            self._app = (
                existing if isinstance(existing, QApplication) else QApplication()
            )
        if self._stack is None:
            self._stack = QStackedWidget()
            window = MainWindow()
            if self._config is not None:
                self._config(window)
            window.setCentralWidget(self._stack)
            self._window = window
        assert self._window is not None
        return self._app, self._window, self._stack

    # -- screen bookkeeping ---------------------------------------------

    def _drop_widget(self, widget: QWidget | None) -> None:
        if widget is None or self._stack is None:
            return
        if isValid(widget):
            self._stack.removeWidget(widget)
            widget.deleteLater()

    def _drop_temporal(self) -> None:
        widget = self._temporal
        self._temporal = None
        self._drop_widget(widget)

    def _show_persistent(self, widget: QWidget) -> None:
        _, _, stack = self._ensure_qt()
        self._drop_temporal()
        if stack.indexOf(widget) == -1:
            stack.addWidget(widget)
        stack.setCurrentWidget(widget)

    def _show_temporal(self, widget: QWidget) -> None:
        _, _, stack = self._ensure_qt()
        self._drop_temporal()
        stack.addWidget(widget)
        stack.setCurrentWidget(widget)
        self._temporal = widget

    def _make_cached_screen(
        self, func: Callable[[], QWidget]
    ) -> Callable[[], None]:
        cached: QWidget | None = None

        def reset() -> None:
            nonlocal cached
            widget = cached
            cached = None
            self._drop_widget(widget)

        def navigate() -> None:
            nonlocal cached
            if cached is None or not isValid(cached):
                cached = func()
            self._show_persistent(cached)

        self._resets.append(reset)
        if self._defaultScreen is None:
            self._defaultScreen = navigate
        return navigate

    def _make_temporal_screen[**P](
        self, func: Callable[P, QWidget]
    ) -> Callable[P, None]:
        def reset() -> None:
            self._drop_temporal()

        def navigate(*args: P.args, **kwargs: P.kwargs) -> None:
            widget = func(*args, **kwargs)
            self._show_temporal(widget)

        self._resets.append(reset)
        return navigate

    # -- public registration API ----------------------------------------

    @classmethod
    def register_cached(
        cls, func: Callable[[], QWidget]
    ) -> Callable[[], None]:
        """Register a zero-arg factory as a lazy, cached screen."""
        return cls.instance()._make_cached_screen(func)

    @classmethod
    def register_temporal(
        cls, func: Callable[P, QWidget]
    ) -> Callable[P, None]:
        """Register a factory as a screen rebuilt on every call."""
        return cls.instance()._make_temporal_screen(func)

    # -- event loop ------------------------------------------------------

    @classmethod
    def run(cls, main: Callable[[], None] | None = None) -> int:
        """Show ``main`` (or the default screen) and start the event loop."""
        return cls.instance()._run(main)

    def _run(self, main: Callable[[], None] | None = None) -> int:
        target = main if main is not None else self._defaultScreen
        if target is None:
            raise RuntimeError("Register a screen or pass one to 'run'")
        if self._running:
            raise RuntimeError("Application is already running")
        app, window, _ = self._ensure_qt()
        self._running = True
        try:
            window.show()
            target()
            return app.exec()
        finally:
            self._running = False

    @classmethod
    def restart(cls, main: Callable[[], None] | None = None) -> None:
        """Drop all screens and show ``main`` (or the default) from scratch."""
        cls.instance()._restart(main)

    def _restart(self, main: Callable[[], None] | None = None) -> None:
        if not self._running:
            raise RuntimeError("Use 'run' before a restart")
        target = main if main is not None else self._defaultScreen
        if target is None:
            raise RuntimeError("Register a screen or pass one to 'restart'")
        for reset in self._resets:
            reset()
        target()


@overload
def Composable(func: Callable[[], QWidget], /) -> Callable[[], None]: ...


@overload
def Composable(
    *, temporal: bool = False
) -> Callable[[Callable[P, QWidget]], Callable[P, None]]: ...


def Composable(
    func: Callable[..., QWidget] | None = None, /, *, temporal: bool = False
) -> Any:
    """Decorator: turn a widget factory into a navigation callable.

    By default the screen is built lazy once and cached. Pass
    ``temporal=True`` to rebuild a fresh widget on every call.
    """

    def decorate(factory: Callable[..., QWidget]) -> Callable[..., None]:
        if temporal:
            return Application.register_temporal(factory)
        return Application.register_cached(factory)

    if func is None:
        return decorate
    return decorate(func)


__all__ = ["Application", "Composable"]
