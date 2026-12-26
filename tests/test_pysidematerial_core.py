"""Tests for ``SMTR4.PySideMaterial.core``."""

from __future__ import annotations

from PySide6.QtWidgets import QSizePolicy, QWidget

from SMTR4.PySideMaterial.core import (
    Font,
    ObjectProperty,
    Stretch,
    Styles,
    ignore_args_exec,
)


class TestFont:
    def test_font_properties(self, qapp):
        font = Font("Arial", 14, True)

        assert font.family() == "Arial"
        assert font.pointSize() == 14
        assert font.bold() is True

    def test_font_defaults(self, qapp):
        font = Font("Times New Roman")

        assert font.family() == "Times New Roman"
        assert font.pointSize() == 11
        assert font.bold() is False


class TestStyles:
    def test_apply_sets_merged_stylesheet(self, qapp):
        Styles.apply(qapp)

        stylesheet = qapp.styleSheet()
        assert "BottomBarButton" in stylesheet
        assert "BottomBarButton:hover" in stylesheet


class TestStretch:
    def test_default_and_custom_value(self):
        assert Stretch().val == 1
        assert Stretch(3).val == 3


class TestIgnoreArgsExec:
    def test_binds_arguments_and_ignores_runtime_ones(self):
        calls = []

        def handler(a: int, *, b: int) -> str:
            calls.append((a, b))
            return "result"

        bound = ignore_args_exec(handler, 1, b=2)

        assert bound() == "result"
        assert bound("ignored", extra=True) == "result"
        assert calls == [(1, 2), (1, 2)]


class TestObjectProperty:
    def test_size_policy(self, qapp):
        widget = QWidget()

        result = ObjectProperty.SizeProperty.SizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )(widget)

        assert result is widget
        assert widget.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Expanding
        assert widget.sizePolicy().verticalPolicy() == QSizePolicy.Policy.Fixed

    def test_maximum_size(self, qapp):
        widget = QWidget()

        result = ObjectProperty.SizeProperty.MaximumSize(width=120, height=80)(widget)

        assert result is widget
        assert widget.maximumWidth() == 120
        assert widget.maximumHeight() == 80

    def test_maximum_size_leaves_omitted_dimension_untouched(self, qapp):
        widget = QWidget()
        default_height = widget.maximumHeight()

        ObjectProperty.SizeProperty.MaximumSize(width=120)(widget)

        assert widget.maximumWidth() == 120
        assert widget.maximumHeight() == default_height

    def test_content_margins(self, qapp):
        widget = QWidget()

        result = ObjectProperty.Appareance.ContentMargins(1, 2, 3, 4)(widget)

        assert result is widget
        margins = widget.contentsMargins()
        assert (margins.left(), margins.top(), margins.right(), margins.bottom()) == (
            1,
            2,
            3,
            4,
        )
