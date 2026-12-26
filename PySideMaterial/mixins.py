"""Reusable widget mixins."""

from typing import Any, Literal, Self, cast

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QBoxLayout,
    QLayout,
    QSizePolicy,
    QSpacerItem,
    QWidget,
)
from shiboken6 import isValid

from ..core.state import ComputedState, StateVar
from ..definitions import Action, Optional
from .core import Stretch, Styles, ignore_args_exec
from .protocols import (
    EventEmiter,
    ObjectProperty,
    Subscribable,
    SupportsRichTextChanged,
    SupportsSetChecked,
    SupportsSetText,
    SupportsStrTextChanged,
)

type LayoutItem = "QWidget | QLayout | QSpacerItem | Stretch"
type ms = int


class BoxLayoutMixin:
    """Shared behaviour for ``Row``/``Column`` layouts.

    ``setup`` appends widgets, layouts, spacers and stretches in one pass,
    honouring the per-item ``_stretch``/``_alignment`` hints when present.
    """

    _stretch = 0

    def setup(
        self,
        *items: LayoutItem,
        spacing: int = 10,
        stretch: int = 0,
        margins: tuple[int, int, int, int] = (0, 0, 0, 0),
    ) -> None:
        """Append widgets/layouts/spacers/stretches, honoring per-item stretch/alignment."""
        assert isinstance(self, QBoxLayout)

        self._stretch = stretch
        self.setSpacing(spacing)
        self.setContentsMargins(*margins)

        for item in items:
            match item:
                case QWidget():
                    self.addWidget(
                        item,
                        getattr(item, "_stretch", 0),
                        getattr(item, "_alignment", Qt.AlignmentFlag(0)),
                    )
                case QLayout():
                    self.addLayout(item, getattr(item, "_stretch", 0))
                case QSpacerItem():
                    self.addSpacerItem(item)
                case Stretch():
                    self.addStretch(item.val)

    @classmethod
    def withProperties[T](cls: type[T], *properties: ObjectProperty) -> type[T]:
        """Return a subclass that applies ``properties`` in every instance's ``__init__``."""
        assert issubclass(cls, QBoxLayout)

        def __init__(self: Any, *args: Any, **kwargs: Any) -> None:
            super(new_cls, self).__init__(*args, **kwargs)
            for p in properties:
                p(self)

        new_cls = type(
            f"Standardized[{cls.__name__}]",
            (cls,),
            {
                "__init__": __init__,
                "__module__": cls.__module__,
            },
        )
        return cast(type[T], new_cls)


class WidgetPropsMixin:
    """Fluent, chainable configuration API for widgets.

    Every ``with*``/``on*``/``...By`` method mutates the underlying widget and
    returns ``self``, so configuration reads top-to-bottom. Reactive methods
    (``enabledBy``, ``textBy``, ...) subscribe the widget to an event and
    detach the subscription automatically when the widget is destroyed.
    """

    @property
    def _widget(self) -> QWidget:
        assert isinstance(self, QWidget)
        return self

    def _bind(self, event: Any, callback: Action[...]) -> None:
        """Subscribes ``callback`` to ``event`` and cleans it up on widget destroy."""
        w = self._widget

        def _safe_callback(*args: Any) -> None:
            try:
                callback(*args)
            except RuntimeError:
                # The only case worth ignoring: the target C++ object is gone.
                if not isValid(w):
                    return

                raise

        sub = event.connect(_safe_callback)
        if callable(sub):
            w.destroyed.connect(ignore_args_exec(sub))
        elif hasattr(event, "disconnect"):
            w.destroyed.connect(ignore_args_exec(event.disconnect, _safe_callback))

    def withLayout(self, layout: QLayout) -> Self:
        w = self._widget
        w.setLayout(layout)
        return self

    def withFont(self, font: QFont) -> Self:
        w = self._widget
        w.setFont(font)
        return self

    def withStretch(self, stretch: int) -> Self:
        setattr(self, "_stretch", stretch)
        return self

    def withWidgetName(self, name: str) -> Self:
        """Set ``objectName`` and rename any matching ``#oldName`` stylesheet selector."""
        w = self._widget
        old_name = w.objectName()
        w.setObjectName(name)
        if old_name and f"#{old_name} {{" in w.styleSheet():
            w.setStyleSheet(w.styleSheet().replace(f"#{old_name} {{", f"#{name} {{"))
        return self

    def withFixedSize(
        self, width: int | None = None, height: int | None = None
    ) -> Self:
        w = self._widget
        if width is not None:
            w.setFixedWidth(width)
        if height is not None:
            w.setFixedHeight(height)
        return self

    def withMinimumSize(
        self, width: int | None = None, height: int | None = None
    ) -> Self:
        w = self._widget
        if width is not None:
            w.setMinimumWidth(width)
        if height is not None:
            w.setMinimumHeight(height)
        return self

    def withMaximumSize(
        self, width: int | None = None, height: int | None = None
    ) -> Self:
        w = self._widget
        if width is not None:
            w.setMaximumWidth(width)
        if height is not None:
            w.setMaximumHeight(height)
        return self

    def enabledBy(self, event: EventEmiter[bool], disabled: bool = True) -> Self:
        """Mirror an event's boolean payload on the widget's enabled state."""
        w = self._widget
        initial = bool(getattr(event, "value", not disabled))
        w.setEnabled(initial)
        self._bind(event, w.setEnabled)
        return self

    def hiddenBy(self, event: EventEmiter[bool], hidden: bool = True) -> Self:
        """Mirror an event's boolean payload on the widget's hidden state."""
        w = self._widget
        initial = bool(getattr(event, "value", hidden))
        w.setHidden(initial)
        self._bind(event, w.setHidden)
        return self

    def hiddenUntil(self, event: EventEmiter[[]], hidden: bool = True) -> Self:
        """Start hidden and reveal the widget on the first ``event``."""
        w = self._widget
        w.setHidden(hidden)
        self._bind(event, lambda: w.setHidden(False))
        return self

    def withStyleSheet(self, style_sheet: str) -> Self:
        w = self._widget
        w.setStyleSheet(style_sheet)
        return self

    def withSizePolicy(
        self, horizontal: QSizePolicy.Policy, vertical: QSizePolicy.Policy
    ) -> Self:
        w = self._widget
        w.setSizePolicy(horizontal, vertical)
        return self

    def withAlignment(self, alignment: Qt.AlignmentFlag) -> Self:
        """Alignment used when this widget is placed inside a Row or Column."""
        setattr(self, "_alignment", alignment)
        return self

    def bordered(
        self,
        color: str = "#414141",
        width: int = 1,
        radius: int = 8,
        style: Literal["solid", "dashed", "dotted"] = "solid",
    ) -> Self:
        """Adds a border rule scoped strictly to this widget via objectName."""
        w = self._widget
        if not w.objectName():
            w.setObjectName(f"_bordered_{id(w)}")

        selector = f"#{w.objectName()}"
        rule = (
            f"{selector} {{ border: {width}px {style} {color};"
            f" border-radius: {radius}px; }}"
        )
        existing = [
            line
            for line in w.styleSheet().splitlines()
            if not line.startswith(f"{selector} {{ border:")
        ]
        existing.append(rule)
        w.setStyleSheet("\n".join(existing))
        return self

    def enabledByAll(self, *conditions: StateVar[bool], disabled: bool = True) -> Self:
        """Enables the widget only while every given condition is true."""
        w = self._widget
        if not conditions:
            w.setDisabled(disabled)
            return self

        combined = ComputedState(*conditions, converter=lambda *values: all(values))

        refs: list[Any] = getattr(w, "_reactive_refs", [])
        refs.append(combined)
        setattr(w, "_reactive_refs", refs)

        w.setEnabled(combined.value)
        self._bind(combined, w.setEnabled)

        def _release(*_: Any) -> None:
            # Detach from the shared condition states and drop the strong ref.
            combined.dispose()
            try:
                refs.remove(combined)
            except ValueError:
                pass

        if isValid(w):
            w.destroyed.connect(ignore_args_exec(_release))
        else:
            _release()

        return self

    def executeIn(self, action: Action[[]], time: ms) -> Self:
        """Run ``action`` once after ``time`` ms; the timer cleans itself up."""
        w = self._widget
        timer = QTimer(w)
        timer.singleShot(
            time, lambda: (action(), timer.setParent(None), timer.deleteLater())
        )
        return self

    def executeInterval(
        self, action: Action[[]], time: ms, name: Optional[str]
    ) -> Self:
        """Run ``action`` every ``time`` ms; optionally expose the timer as ``widget.<name>``."""
        w = self._widget
        timer = QTimer(w)
        timer.timeout.connect(action)
        timer.start(time)
        if name is not None:
            setattr(w, name, timer)
        return self

    @classmethod
    def runApp(cls) -> None:
        """Show a ``cls`` instance, apply styles, and run the loop if it created the app."""
        app = QApplication.instance()
        owns_app = app is None

        if owns_app:
            app = QApplication([])

        if not isinstance(app, QApplication):
            raise RuntimeError("An existing QApplication is required")

        cls._app_instance = app
        w = cast(QWidget, cast(object, cls()))
        w.show()

        Styles.apply(app)
        if owns_app:
            app.exec()

    @classmethod
    def withProperties[T](
        cls: type[T], object_name: str, *properties: ObjectProperty
    ) -> type[T]:
        """Return a subclass with a fixed ``objectName`` that applies ``properties`` on init."""
        assert issubclass(cls, QWidget)

        def __init__(self: Any, *args: Any, **kwargs: Any) -> None:
            super(new_cls, self).__init__(*args, **kwargs)
            self.setObjectName(object_name)
            for p in properties:
                p(self)

        new_cls = type(
            object_name,
            (cls,),
            {
                "__init__": __init__,
                "__module__": cls.__module__,
            },
        )
        return cast(type[T], new_cls)


class ButtonMixin(WidgetPropsMixin):
    """Click/toggle callbacks for ``QAbstractButton`` subclasses."""

    @property
    def _button(self) -> QAbstractButton:
        assert isinstance(self, QAbstractButton)
        return self

    def onClick(self, action: Action[[]]) -> Self:
        self._button.clicked.connect(action)
        return self

    def onPress(self, action: Action[[]]) -> Self:
        self._button.pressed.connect(action)
        return self

    def onRelease(self, action: Action[[]]) -> Self:
        self._button.released.connect(action)
        return self

    def onToggle(self, action: Action[[bool]]) -> Self:
        self._button.toggled.connect(action)
        return self


class SetTextMixin(WidgetPropsMixin):
    """Widgets whose text can be driven by an event."""

    def textBy(self, event: Subscribable[str]) -> Self:
        """Drive the widget's text from an event/state."""
        target = cast(SupportsSetText, cast(object, self))
        self._bind(event, target.setText)
        return self

    def clear(self) -> None:
        target = cast(SupportsSetText, cast(object, self))
        target.setText("")

    clean = clear


class LineTextMixin(SetTextMixin):
    """Single-line text input that can also write edits into a ``StateVar``."""

    def writeOn(self, state: StateVar[str]) -> Self:
        """Mirror every text edit into ``state``."""
        target = cast(SupportsStrTextChanged, cast(object, self))
        target.textChanged.connect(state.set_value)
        return self


class RichTextMixin(SetTextMixin):
    """Multi-line rich text widget; edits are mirrored as plain text."""

    def writeOn(self, state: StateVar[str]) -> Self:
        """Mirror every edit into ``state`` as plain text."""
        target = cast(SupportsRichTextChanged, cast(object, self))
        target.textChanged.connect(lambda: state.set_value(target.toPlainText()))
        return self


class CheckableMixin(ButtonMixin):
    """Two-way binding between a checkable button and an event/state."""

    def checkBy(self, event: Subscribable[bool]) -> Self:
        """Drive the checked state from an event/state."""
        target = cast(SupportsSetChecked, cast(object, self))
        self._bind(event, target.setChecked)
        return self

    def checkOn(self, event: EventEmiter[bool]) -> Self:
        """Publish every toggle to ``event``."""
        target = cast(SupportsSetChecked, cast(object, self))
        target.toggled.connect(event.emit)
        return self

    def clear(self) -> None:
        target = cast(SupportsSetChecked, cast(object, self))
        target.setChecked(False)

    clean = clear


__all__ = [
    "BoxLayoutMixin",
    "ButtonMixin",
    "CheckableMixin",
    "LineTextMixin",
    "RichTextMixin",
    "SetTextMixin",
    "WidgetPropsMixin",
]
