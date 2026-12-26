"""Tests for ``SMTR4.definitions``."""

from __future__ import annotations

import pytest

from SMTR4.core.state import StateVar
from SMTR4.core.events import Event
from SMTR4.definitions import (
    Action,
    EventEmiter,
    FunctionWithExtras,
    HasId,
    HasValue,
    IllegalExpression,
    Null,
    Nullable,
    NullType,
    Observable,
    Optional,
    Singleton,
    SupportsComparison,
    SupportsJsonTransform,
)


class TestSingleton:
    def test_same_instance_and_init_runs_once(self):
        class Config(Singleton):
            initializations = 0

            def __init__(self, value: int = 0) -> None:
                type(self).initializations += 1
                self.value = value

        first = Config(1)
        second = Config(2)

        assert first is second
        assert first.value == 1
        assert Config.initializations == 1

    def test_subclasses_have_independent_instances(self):
        class First(Singleton):
            pass

        class Second(Singleton):
            pass

        assert First() is First()
        assert Second() is Second()
        assert First() is not Second()


class TestNull:
    def test_null_is_singleton_and_identity(self):
        assert NullType() is Null
        assert isinstance(Null, NullType)

    def test_null_is_falsy_and_repr(self):
        assert bool(Null) is False
        assert repr(Null) == "Null"


class TestProtocols:
    def test_observable_runtime_check(self):
        state = StateVar(1)
        assert isinstance(state, Observable)

        class ValueOnly:
            value = 1

        assert not isinstance(ValueOnly(), Observable)
        assert not isinstance(1, Observable)

    def test_event_emitter_runtime_check(self):
        assert isinstance(Event[[int]](), EventEmiter)

    def test_has_value_runtime_check(self):
        class WithValue:
            value = 1

        class WithoutValue:
            pass

        assert isinstance(WithValue(), HasValue)
        assert not isinstance(WithoutValue(), HasValue)

    def test_supports_json_transform_runtime_check(self):
        class JsonModel:
            def to_json(self) -> dict:
                return {}

            @classmethod
            def from_json(cls, data: dict) -> "JsonModel":
                return cls()

        class NotJson:
            pass

        assert isinstance(JsonModel(), SupportsJsonTransform)
        assert not isinstance(NotJson(), SupportsJsonTransform)

    def test_supports_comparison_runtime_check(self):
        assert isinstance(1, SupportsComparison)

        class Comparable:
            def __eq__(self, value: object) -> bool:
                return True

            def __gt__(self, value: object) -> bool:
                return False

            def __lt__(self, value: object) -> bool:
                return False

        assert isinstance(Comparable(), SupportsComparison)

    def test_non_runtime_protocols_exist_and_are_importable(self):
        assert HasId is not None
        assert FunctionWithExtras is not None

    def test_aliases_and_error_are_importable(self):
        assert Action is not None
        assert Optional is not None
        assert Nullable is not None
        assert issubclass(IllegalExpression, Exception)
