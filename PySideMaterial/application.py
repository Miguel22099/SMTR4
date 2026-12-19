"""Application bootstrap: QApplication, main window, screens and dialogs."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, dataclass_transform

from PySide6.QtWidgets import QApplication, QDialog, QStackedLayout, QWidget

from ..definitions import Singleton
from .widgets import MainWindow, MWidget


@dataclass_transform()
def auto_init[T](cls: type[T]) -> type[T]:
    """Generate ``__init__`` from the class annotations."""

    anotaciones = list(getattr(cls, "__annotations__", {}).keys())

    def __init__(self: T, *args: Any, **kwargs: Any):
        if len(args) > len(anotaciones):
            raise TypeError(
                f"{cls.__name__}() acepta como máximo {len(anotaciones)} "
                + f"argumentos posicionales, pero se dieron {len(args)}"
            )

        asignados = {}
        for nombre, valor in zip(anotaciones, args):
            asignados[nombre] = valor

        for nombre, valor in kwargs.items():
            if nombre in asignados:
                raise TypeError(
                    f"{cls.__name__}() recibió múltiples valores para '{nombre}'"
                )
            if nombre not in anotaciones:
                raise TypeError(
                    f"{cls.__name__}() recibió un argumento inesperado '{nombre}'"
                )
            asignados[nombre] = valor

        for campo in anotaciones:
            if campo in asignados:
                setattr(self, campo, asignados[campo])
            elif hasattr(cls, campo):
                setattr(self, campo, getattr(cls, campo))
            else:
                raise TypeError(f"Falta el argumento obligatorio: '{campo}'")

    cls.__init__ = __init__
    return cls


@auto_init
class ApplicationScreen[**P = []]:
    goto: Callable[P, None]


@auto_init
class ApplicationDialog[**P = []]:
    show: Callable[P, None]
    exec: Callable[P, int]


class Application(Singleton):
    _running: bool = False

    def __init__(self) -> None:
        self.app = QApplication()
        self.mainLayout = QStackedLayout()
        self.mainWindow = MainWindow().withCentralWidget(
            MWidget().withLayout(self.mainLayout)
        )
        self._resets: list[Callable[[], None]] = []
        self._defaultScreen: ApplicationScreen | None = None

    def mainScreenSetup(
        self, func: Callable[[MainWindow], Any]
    ) -> Callable[[MainWindow], Any]:
        """Run ``func`` against the main window to configure it."""
        func(self.mainWindow)
        return func

    def temporalScreen[**P](self, screen: Callable[P, QWidget]) -> ApplicationScreen[P]:
        """Screen that is rebuilt every time it is shown."""
        last: None | QWidget = None

        def goto(*args: P.args, **kwargs: P.kwargs) -> None:
            nonlocal last
            new = screen(*args, **kwargs)

            if last is not None:
                self.mainLayout.removeWidget(last)
                last.deleteLater()

            self.mainLayout.addWidget(new)
            self.mainLayout.setCurrentWidget(new)
            last = new

        def reset() -> None:
            nonlocal last
            if last is not None:
                self.mainLayout.removeWidget(last)
                last.deleteLater()
                last = None

        self._resets.append(reset)
        return ApplicationScreen(goto)

    def screen(
        self, screen: Callable[[], QWidget], *, lazy: bool = True
    ) -> ApplicationScreen:
        """Screen built once (on first show) and then cached."""
        created: QWidget | None = None if lazy else screen()
        if created is not None:
            self.mainLayout.addWidget(created)

        def goto() -> None:
            nonlocal created
            if created is None:
                created = screen()
                self.mainLayout.addWidget(created)
            self.mainLayout.setCurrentWidget(created)

        def reset() -> None:
            nonlocal created
            if created is not None:
                self.mainLayout.removeWidget(created)
                created.deleteLater()
                created = None

        self._resets.append(reset)
        handle = ApplicationScreen(goto)
        if self._defaultScreen is None:
            self._defaultScreen = handle
        return handle

    def dialog[**P](self, dialog: Callable[P, QDialog]) -> ApplicationDialog[P]:
        """Dialog factory exposing non-modal ``show`` and modal ``exec``."""
        buffer = []

        def show(*args: P.args, **kwargs: P.kwargs) -> None:
            nonlocal buffer
            d = dialog(*args, **kwargs)

            def cleanup():
                if d in buffer:
                    buffer.remove(d)
                    d.deleteLater()

            def forget(*_: Any) -> None:
                if d in buffer:
                    buffer.remove(d)

            d.finished.connect(cleanup)
            d.destroyed.connect(forget)

            buffer.append(d)
            d.show()

        def exec(*args: P.args, **kwargs: P.kwargs) -> int:
            d = dialog(*args, **kwargs)
            return d.exec()

        return ApplicationDialog(show, exec)

    def run(self, main: ApplicationScreen | None = None) -> None:
        main = main if main is not None else self._defaultScreen
        if main is None:
            raise RuntimeError("Register a screen or pass one to 'run'")

        main.goto()
        if not self._running:
            self._running = True
            self.mainWindow.show()
            self.app.exec()

    def restart(self, main: ApplicationScreen | None = None) -> None:
        """Drop the current screens and show ``main`` from scratch."""
        if not self._running:
            raise RuntimeError("Use 'run' before a restart")

        main = main if main is not None else self._defaultScreen
        if main is None:
            raise RuntimeError("Register a screen or pass one to 'restart'")

        for reset in self._resets:
            reset()
        main.goto()


__all__ = ["Application", "ApplicationDialog", "ApplicationScreen", "auto_init"]
