"""Shared pytest configuration for the SMTR4 test-suite."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Qt needs a platform plugin even for headless widget construction.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Import SMTR4 as a package: its modules use relative imports (``..definitions``),
# so the repository parent directory must be importable.
ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT.parent
if str(PARENT) not in sys.path:
    sys.path.insert(0, str(PARENT))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    """Single QApplication shared by every widget test."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app
