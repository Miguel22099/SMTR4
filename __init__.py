"""SMTR4: signal-driven state, descriptors and an extended Python importer."""

from . import core, data, definitions, descriptors
from .parser.importer import install

__all__ = ["core", "data", "definitions", "descriptors", "install"]
