"""Tests for ``SMTR4.descriptors``."""

from __future__ import annotations

import dataclasses

import pytest

from SMTR4.core.events import Event
from SMTR4.descriptors import (
    Descriptor,
    Signal,
    apply_descriptors,
    collect_descriptors,
    declarative,
    declarative_dataclass,
)


class Constant(Descriptor):
    def __init__(self, value: object) -> None:
        super().__init__()
        self.value = value
        self.created = 0

    def create(self, instance: object) -> dict[str, object]:
        self.created += 1
        return {"instance": instance, "value": self.value}


class TestDescriptorBase:
    def test_cannot_instantiate_without_create(self):
        class Incomplete(Descriptor):
            pass

        with pytest.raises(TypeError):
            Incomplete()  # type: ignore[abstract]

    def test_set_name_records_owner_and_name(self):
        descriptor = Constant(1)

        class Owner:
            attr = descriptor

        assert descriptor.declared_on is Owner
        assert descriptor.name == "attr"

    def test_class_level_descriptor_calls_fail_loudly(self):
        class Owner:
            sig = Signal()

        with pytest.raises(RuntimeError, match="This is a descriptor"):
            Owner.sig.connect(lambda: None)

        raw = Signal()
        with pytest.raises(RuntimeError, match="This is a descriptor"):
            raw.emit(1)

    def test_collect_descriptors_honors_mro_overrides_and_hiding(self):
        class Base:
            kept = Signal()
            hidden = Signal()

        class Child(Base):
            hidden = "plain attribute"
            own = Signal()

        descriptors = collect_descriptors(Child)

        assert set(descriptors) == {"kept", "own"}
        assert descriptors["kept"] is Base.__dict__["kept"]
        assert descriptors["own"] is Child.__dict__["own"]

    def test_collect_descriptors_last_descriptor_wins(self):
        class Base:
            sig = Signal()

        class Child(Base):
            sig = Signal()

        assert collect_descriptors(Child)["sig"] is Child.__dict__["sig"]


class TestSignal:
    def test_plain_signal_is_per_instance_event(self):
        @declarative
        class Widget:
            changed = Signal()

        first = Widget()
        second = Widget()

        assert isinstance(first.changed, Event)
        assert first.changed is not second.changed
        assert first.changed is not Widget.__dict__["changed"]

    def test_remember_drops_duplicate_emissions_by_default(self):
        @declarative
        class Widget:
            changed = Signal()

        widget = Widget()
        seen = []
        widget.changed.connect(seen.append)

        widget.changed.emit(1)
        widget.changed.emit(1)
        widget.changed.emit(2)

        assert seen == [1, 2]

    def test_remember_can_be_disabled(self):
        @declarative
        class Widget:
            changed = Signal(remember=False)

        widget = Widget()
        seen = []
        widget.changed.connect(seen.append)

        widget.changed.emit(1)
        widget.changed.emit(1)

        assert seen == [1, 1]

    def test_signal_attribute_installs_emitting_property(self):
        @declarative
        class User:
            nameChanged = Signal("name")

            def __init__(self, name: str) -> None:
                self.name = name

        user = User("Ana")
        seen = []
        user.nameChanged.connect(seen.append)

        assert user.name == "Ana"
        assert isinstance(User.__dict__["name"], property)

        user.name = "Bea"
        assert user.name == "Bea"
        assert seen == ["Bea"]

        user.name = "Bea"
        assert seen == ["Bea"]  # remember defaults to True

    def test_signal_attribute_without_remember_emits_repeats(self):
        @declarative
        class User:
            nameChanged = Signal("name", remember=False)

            def __init__(self, name: str) -> None:
                self.name = name

        user = User("Ana")
        seen = []
        user.nameChanged.connect(seen.append)

        user.name = "Bea"
        user.name = "Bea"

        assert seen == ["Bea", "Bea"]

    def test_declaring_class_does_not_need_explicit_init(self):
        @declarative
        class Model:
            valueChanged = Signal("value")

            value = 0

        model = Model()
        seen = []
        model.valueChanged.connect(seen.append)

        model.value = 3

        assert seen == [3]


class TestApplyDescriptors:
    def test_descriptors_materialize_per_instance(self):
        @declarative
        class Model:
            constant = Constant(10)
            changed = Signal()

        first = Model()
        second = Model()

        assert first.constant == {"instance": first, "value": 10}
        assert second.constant == {"instance": second, "value": 10}
        assert first.constant is not second.constant
        assert Model.__dict__["constant"].created == 2

    def test_apply_descriptors_is_idempotent(self):
        @declarative
        class Model:
            constant = Constant(1)

        returned = apply_descriptors(Model)
        first = Model()
        second = Model()

        assert returned is Model
        assert Model.__dict__["constant"].created == 2
        assert first.constant["value"] == 1

    def test_apply_descriptors_without_descriptors_marks_class(self):
        class Plain:
            pass

        returned = apply_descriptors(Plain)

        assert returned is Plain
        assert apply_descriptors(Plain) is Plain

    def test_inherited_signal_is_initialized_once(self):
        @declarative
        class Base:
            constant = Constant(1)

        @declarative
        class Child(Base):
            pass

        child = Child()

        assert child.constant == {"instance": child, "value": 1}
        assert Base.__dict__["constant"].created == 1

    def test_declarative_dataclass(self):
        @declarative_dataclass
        class Item:
            name: str
            changed = Signal("name")

        assert dataclasses.is_dataclass(Item)
        item = Item("first")
        seen = []
        item.changed.connect(seen.append)

        assert item.name == "first"
        item.name = "second"
        assert item.name == "second"
        assert seen == ["second"]

        other = Item("other")
        assert other.name == "other"
        assert other.changed is not item.changed
