"""Tests for ``SMTR4.properties``."""

from __future__ import annotations

import pytest

from SMTR4.core.events import Event
from SMTR4.properties import Property, Readonly, Signal


class TestProperty:
    def test_class_access_returns_descriptor(self):
        class Model:
            value = Property(int)

        descriptor = Model.__dict__["value"]

        assert Model.value is descriptor

    def test_stores_value_per_instance(self):
        class Model:
            value = Property(int)

        first = Model()
        second = Model()
        first.value = 1
        second.value = 2

        assert first.value == 1
        assert second.value == 2

    def test_uninitialized_attribute_raises(self):
        class Model:
            value = Property(int)

        with pytest.raises(RuntimeError):
            _ = Model().value

    def test_getter_returns_stored_value(self):
        class Model:
            value = Property(int)

        model = Model()
        model.value = 7

        assert Model.__dict__["value"].getter(model) == 7


class TestReadonly:
    def test_initial_assignment_succeeds(self):
        class Model:
            name = Readonly(str)

        model = Model()
        model.name = "Ana"

        assert model.name == "Ana"

    def test_second_assignment_raises(self):
        class Model:
            name = Readonly(str)

        model = Model()
        model.name = "Ana"

        with pytest.raises(RuntimeError):
            model.name = "Bea"

        assert model.name == "Ana"


class TestSignal:
    def test_assignment_stores_value_and_emits(self):
        class Widget:
            value = Signal(int)

        seen: list[int] = []

        @Widget.value.subscribe
        def on_value(value: int) -> None:
            seen.append(value)

        widget = Widget()
        widget.value = 2

        assert widget.value == 2
        assert seen == [2]

    def test_subscribe_returns_original_callable(self):
        class Widget:
            value = Signal(int)

        def callback(value: int) -> int:
            return value * 2

        assert Widget.value.subscribe(callback) is callback

    def test_subscribe_before_first_assignment(self):
        class Widget:
            value = Signal(int)

        seen: list[int] = []

        @Widget.value.subscribe
        def on_value(value: int) -> None:
            seen.append(value)

        widget = Widget()
        widget.value = 3
        widget.value = 4

        assert seen == [3, 4]

    def test_subscription_receives_emissions_from_every_instance(self):
        class Widget:
            value = Signal(int)

        seen: list[int] = []

        @Widget.value.subscribe
        def on_value(value: int) -> None:
            seen.append(value)

        first = Widget()
        second = Widget()
        first.value = 1
        second.value = 2

        assert seen == [1, 2]
        assert isinstance(first.__dict__["_event_value"], Event)
        assert first.__dict__["_event_value"] is not second.__dict__["_event_value"]

    def test_get_event_returns_per_instance_event(self):
        class Widget:
            value = Signal(int)

        first = Widget()
        second = Widget()
        first_event = Widget.value.get_event(first)

        assert isinstance(first_event, Event)
        assert first_event is Widget.value.get_event(first)
        assert first_event is not Widget.value.get_event(second)

        seen: list[int] = []
        first_event.connect(seen.append)
        first.value = 5

        assert seen == [5]

    def test_uninitialized_signal_raises(self):
        class Widget:
            value = Signal(int)

        with pytest.raises(RuntimeError):
            _ = Widget().value


class TestMixed:
    def test_combined_descriptor_merges_operations(self):
        from SMTR4.properties import Condition, Mixed

        class Model:
            value = Condition(int, lambda v: v >= 0) | Readonly(int) | Signal(int)

        assert isinstance(Model.__dict__["value"], Mixed)

        seen: list[int] = []
        Model.value.subscribe(seen.append)

        model = Model()
        model.value = 1

        assert model.value == 1
        assert seen == [1]

    def test_condition_and_readonly_enforced(self):
        from SMTR4.properties import Condition, Readonly

        class Model:
            value = Condition(int, lambda v: v >= 0) | Readonly(int)

        model = Model()

        with pytest.raises(ValueError):
            model.value = -1

        model.value = 3

        with pytest.raises(RuntimeError):
            model.value = 4

        assert model.value == 3

    def test_chained_or_is_associative(self):
        from SMTR4.properties import Condition, Readonly, Signal

        class Model:
            value = Signal(int) | Condition(int, lambda v: v > 0) | Readonly(int)

        model = Model()
        seen: list[int] = []
        Model.value.subscribe(seen.append)
        model.value = 2

        with pytest.raises(RuntimeError):
            model.value = 3

        assert seen == [2]
