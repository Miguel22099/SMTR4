"""Tests for ``SMTR4.descriptors``."""

from __future__ import annotations

import pytest

from SMTR4.core.events import Event
from SMTR4.descriptors import Declarative, Descriptor, Signal


class Constant(Descriptor):
    def __init__(self, value: object) -> None:
        self.value = value
        self.created = 0

    def create(self, instance: object) -> dict[str, object]:
        self.created += 1
        return {"instance": instance, "value": self.value}


class TestDescriptorBase:
    def test_cannot_instantiate_without_create(self):
        class Incomplete(Descriptor):  # pyright: ignore[reportImplicitAbstractClass]
            pass

        with pytest.raises(TypeError):
            Incomplete()  # pyright: ignore[reportAbstractUsage]  # ty: ignore[abstract-class-instantiation]

    def test_set_name_records_name(self):
        descriptor = Constant(1)

        class Owner:
            attr = descriptor

        assert descriptor.name == "attr"

    def test_class_access_returns_descriptor_itself(self):
        class Owner(Declarative):
            sig = Signal()

        raw = Signal()

        class RawOwner(Declarative):
            sig = raw

        assert Owner.sig is Owner.__dict__["sig"]
        assert RawOwner.sig is raw

    def test_descriptor_is_lazily_created_on_access(self):
        class Model(Declarative):
            constant = Constant(10)

        model = Model.__new__(Model)

        assert model.constant == {"instance": model, "value": 10}


class TestDeclarativeCollection:
    def test_collect_honors_mro_overrides_and_hiding(self):
        class Base(Declarative):
            kept = Signal()
            hidden = Signal()

        class Child(Base):
            hidden = "plain attribute"
            own = Signal()

        descriptors = Child._descriptors

        assert set(descriptors) == {"kept", "own"}
        assert descriptors["kept"] is Base.__dict__["kept"]
        assert descriptors["own"] is Child.__dict__["own"]

    def test_last_descriptor_wins(self):
        class Base(Declarative):
            sig = Signal()

        class Child(Base):
            sig = Signal()

        assert Child._descriptors["sig"] is Child.__dict__["sig"]

    def test_descriptors_materialize_per_instance(self):
        class Model(Declarative):
            constant = Constant(10)
            changed = Signal()

        first = Model()
        second = Model()

        assert first.constant == {"instance": first, "value": 10}
        assert second.constant == {"instance": second, "value": 10}
        assert first.constant is not second.constant
        assert Model.__dict__["constant"].created == 2

    def test_inherited_descriptor_is_initialized_once(self):
        class Base(Declarative):
            constant = Constant(1)

        class Child(Base):
            pass

        child = Child()

        assert child.constant == {"instance": child, "value": 1}
        assert Base.__dict__["constant"].created == 1


class TestSignal:
    def test_plain_signal_is_per_instance_event(self):
        class Widget(Declarative):
            changed = Signal()

        first = Widget()
        second = Widget()

        assert isinstance(first.changed, Event)
        assert first.changed is not second.changed
        assert first.changed is not Widget.__dict__["changed"]

    def test_default_mode_emits_repeats(self):
        class Widget(Declarative):
            changed = Signal[[int]]()

        widget = Widget()
        seen: list[int] = []
        widget.changed.connect(seen.append)

        widget.changed.emit(1)
        widget.changed.emit(1)
        widget.changed.emit(2)

        assert seen == [1, 1, 2]

    def test_unique_mode_drops_duplicate_emissions(self):
        class Widget(Declarative):
            changed = Signal[[int]](mode="unique")

        widget = Widget()
        seen: list[int] = []
        widget.changed.connect(seen.append)

        widget.changed.emit(1)
        widget.changed.emit(1)
        widget.changed.emit(2)

        assert seen == [1, 2]

    def test_signal_attribute_installs_emitting_property(self):
        class User(Declarative):
            nameChanged = Signal[str]("name")

            def __init__(self, name: str) -> None:
                super().__init__()
                self.name = name

        user = User("Ana")
        seen: list[str] = []
        user.nameChanged.connect(seen.append)

        assert user.name == "Ana"
        assert isinstance(User.__dict__["name"], property)

        user.name = "Bea"
        assert user.name == "Bea"
        assert seen == ["Bea"]

    def test_signal_attribute_in_unique_mode_dedups(self):
        class User(Declarative):
            nameChanged = Signal[str]("name", mode="unique")

            def __init__(self, name: str) -> None:
                super().__init__()
                self.name = name

        user = User("Ana")
        seen: list[str] = []
        user.nameChanged.connect(seen.append)

        user.name = "Bea"
        user.name = "Bea"

        assert seen == ["Bea"]

    def test_declaring_class_does_not_need_explicit_init(self):
        class Model(Declarative):
            valueChanged = Signal[int]("value")

            value = 0

        model = Model()
        seen: list[int] = []
        model.valueChanged.connect(seen.append)

        model.value = 3

        assert seen == [3]
