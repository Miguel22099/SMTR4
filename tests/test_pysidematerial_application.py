"""Tests for ``SMTR4.PySideMaterial.application``."""

from __future__ import annotations

import os
import subprocess
import sys
import types
from pathlib import Path

import pytest

import SMTR4.PySideMaterial.application as application_module
from SMTR4.PySideMaterial.application import Application, Composable
from SMTR4.PySideMaterial.widgets import MWidget, MainWindow


@pytest.fixture
def application(qapp, monkeypatch):
    monkeypatch.setattr(application_module.Application, "_instance", None, raising=False)
    monkeypatch.setattr(application_module.Application, "_initialized", False, raising=False)

    yield Application.instance()

    monkeypatch.setattr(application_module.Application, "_instance", None, raising=False)
    monkeypatch.setattr(application_module.Application, "_initialized", False, raising=False)


class TestApplicationConfiguration:
    def test_import_has_no_qt_side_effect(self):
        parent = Path(__file__).resolve().parents[2]
        code = (
            "from PySide6.QtWidgets import QApplication\n"
            "from SMTR4.PySideMaterial import Application, Composable\n"
            "assert QApplication.instance() is None\n"
        )

        result = subprocess.run(
            [sys.executable, "-c", code],
            env={
                **os.environ,
                "PYTHONPATH": str(parent),
                "QT_QPA_PLATFORM": "offscreen",
            },
            capture_output=True,
            text=True,
        )

        assert result.returncode == 0, result.stderr

    def test_is_singleton_and_builds_main_window_lazily(self, application, qapp):
        assert Application() is application
        assert application._stack is None

        assert application.app is qapp
        assert isinstance(application.mainWindow, MainWindow)
        assert application.mainWindow.centralWidget() is application.stack

    def test_configure_runs_when_window_is_built(self, application):
        seen = []

        @Application.configure
        def configure(window):
            seen.append(window)

        assert seen == []

        window = application.mainWindow
        assert seen == [window]

    def test_main_screen_setup_runs_and_returns_function(self, application):
        seen = []

        def configure(window):
            seen.append(window)

        result = application.mainScreenSetup(configure)

        assert result is configure
        assert seen == [application.mainWindow]

    def test_rejects_existing_non_gui_qcoreapplication(self):
        parent = Path(__file__).resolve().parents[2]
        code = (
            "from PySide6.QtCore import QCoreApplication\n"
            "from SMTR4.PySideMaterial.application import Application\n"
            "core = QCoreApplication([])\n"
            "try:\n"
            "    Application.instance().mainWindow\n"
            "except RuntimeError as exc:\n"
            "    assert 'non-GUI QCoreApplication' in str(exc)\n"
            "else:\n"
            "    raise AssertionError('expected RuntimeError')\n"
        )

        result = subprocess.run(
            [sys.executable, "-c", code],
            env={**os.environ, "PYTHONPATH": str(parent)},
            capture_output=True,
            text=True,
        )

        assert result.returncode == 0, result.stderr


class TestComposable:
    def test_cached_composable(self, application):
        created = []

        @Composable
        def home():
            widget = MWidget()
            created.append(widget)
            return widget

        assert created == []
        assert application._defaultScreen is home

        home()
        assert len(created) == 1
        assert application.stack.currentWidget() is created[0]

        home()
        assert len(created) == 1
        assert application.stack.currentWidget() is created[0]
        assert application.stack.count() == 1

    def test_temporal_composable(self, application):
        created = []

        @Composable(temporal=True)
        def detail(name, *, suffix):
            widget = MWidget().withWidgetName(f"{name}-{suffix}")
            created.append(widget)
            return widget

        detail("a", suffix="1")
        assert len(created) == 1
        assert application.stack.currentWidget() is created[0]
        assert application.stack.count() == 1

        detail("b", suffix="2")
        assert len(created) == 2
        assert application.stack.currentWidget() is created[1]
        assert application.stack.count() == 1
        assert created[1].objectName() == "b-2"

    def test_temporal_is_dropped_when_switching_to_cached(self, application):
        @Composable
        def home():
            return MWidget()

        @Composable(temporal=True)
        def detail():
            return MWidget()

        home()
        detail()
        assert application.stack.count() == 2

        home()
        assert application.stack.count() == 1
        assert application._temporal is None

    def test_only_first_cached_composable_becomes_default(self, application):
        @Composable
        def first():
            return MWidget()

        @Composable
        def second():
            return MWidget()

        assert application._defaultScreen is first
        assert second is not first

    def test_temporal_composable_does_not_become_default(self, application):
        @Composable(temporal=True)
        def detail():
            return MWidget()

        assert application._defaultScreen is None


class TestRunAndRestart:
    def test_run_requires_registered_screen(self, application):
        with pytest.raises(RuntimeError, match="Register a screen or pass one to 'run'"):
            application.run()

    def test_run_shows_default_screen_and_starts_loop(self, application):
        created = []

        @Composable
        def home():
            widget = MWidget()
            created.append(widget)
            return widget

        events = []
        application._app = types.SimpleNamespace(exec=lambda: events.append("exec"))

        application.run()

        assert events == ["exec"]
        assert len(created) == 1
        assert application.stack.currentWidget() is created[0]
        assert application.mainWindow.isVisible() is True

    def test_run_accepts_explicit_screen(self, application):
        @Composable
        def first():
            return MWidget()

        created = []

        @Composable
        def second():
            widget = MWidget()
            created.append(widget)
            return widget

        application._app = types.SimpleNamespace(exec=lambda: None)

        application.run(second)

        assert application.stack.currentWidget() is created[0]

    def test_run_rejects_reentrant_call(self, application):
        @Composable
        def home():
            return MWidget()

        errors = []

        def fake_exec():
            try:
                application.run()
            except RuntimeError as exc:
                errors.append(str(exc))
            return 7

        application._app = types.SimpleNamespace(exec=fake_exec)

        assert application.run() == 7
        assert errors == ["Application is already running"]

    def test_restart_requires_run_first(self, application):
        @Composable
        def home():
            return MWidget()

        with pytest.raises(RuntimeError, match="Use 'run' before a restart"):
            application.restart()

    def test_restart_requires_screen(self, application):
        application._running = True

        with pytest.raises(RuntimeError, match="Register a screen or pass one to 'restart'"):
            application.restart()

    def test_restart_rebuilds_cached_screens(self, application):
        created = []

        @Composable
        def home():
            widget = MWidget()
            created.append(widget)
            return widget

        home()
        assert len(created) == 1
        assert application.stack.count() == 1

        application._running = True
        application.restart(home)

        assert len(created) == 2
        assert application.stack.currentWidget() is created[1]
        assert application.stack.count() == 1

    def test_restart_resets_temporal_screens(self, application):
        created = []

        @Composable(temporal=True)
        def detail():
            widget = MWidget()
            created.append(widget)
            return widget

        detail()
        assert len(created) == 1
        assert application.stack.count() == 1

        application._running = True
        application.restart(detail)

        assert len(created) == 2
        assert application.stack.currentWidget() is created[-1]
        assert application.stack.count() == 1

    def test_restart_uses_default_when_no_main_given(self, application):
        created = []

        @Composable
        def home():
            widget = MWidget()
            created.append(widget)
            return widget

        home()
        application._running = True
        application.restart()

        assert len(created) == 2
        assert application.stack.currentWidget() is created[1]
