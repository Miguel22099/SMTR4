"""Tests for ``SMTR4.core.state``."""

from __future__ import annotations

import pytest

from SMTR4.core.events import Event
from SMTR4.core.state import (
    ChainedState,
    ComputedState,
    IntervalStateVar,
    Remember,
    SilencedSignal,
    StateVar,
    StateVarTuple,
    StatusHolder,
)


class TestStateVar:
    def test_initial_value_and_setter_emit(self):
        state = StateVar("a")
        seen = []
        state.connect(seen.append)

        state.value = "b"

        assert state.value == "b"
        assert seen == ["b"]

    def test_set_value_is_alias_of_value_setter(self):
        state = StateVar(1)
        seen = []
        state.connect(seen.append)

        state.set_value(2)

        assert state.value == 2
        assert seen == [2]

    def test_repr_and_str(self):
        state = StateVar(3)

        assert str(state) == "3"
        assert repr(state) == "StateVar: 3"

    def test_disconnect_and_disconnect_all(self):
        state = StateVar(0)
        calls = []

        def listener(value: int) -> None:
            calls.append(value)

        state.connect(listener)
        state.disconnect(listener)
        state.set_value(1)
        state.disconnect(listener)  # no-op

        state.connect(listener)
        state.disconnect_all()
        state.set_value(2)

        assert calls == []

    def test_derivated_state_tracks_source(self):
        source = StateVar(2)
        doubled = source.derivated_state(lambda value: value * 2)

        assert doubled.value == 4

        source.set_value(5)
        assert doubled.value == 10

    def test_disconnect_all_keeps_derivated_state_working(self):
        source = StateVar(1)
        derived = source.derivated_state(lambda value: value + 1)
        listener_calls = []
        source.connect(listener_calls.append)

        source.disconnect_all()
        source.set_value(10)

        assert listener_calls == []
        assert derived.value == 11


class TestIntervalStateVar:
    def test_initial_value_is_clamped(self):
        assert IntervalStateVar(20, 0, 10).value == 10
        assert IntervalStateVar(-5, 0, 10).value == 0

    def test_assignments_are_clamped(self):
        state = IntervalStateVar(5, 0, 10)
        seen = []
        state.connect(seen.append)

        state.set_value(11)
        state.value = -3

        assert state.value == 0
        assert seen == [10, 0]


class TestStateVarTuple:
    def test_initial_and_set_values(self):
        state = StateVarTuple(1, "a")
        seen = []
        state.connect(seen.append)

        assert state.value == (1, "a")

        state.set_values(2, "b")

        assert state.value == (2, "b")
        assert seen == [(2, "b")]


class TestComputedState:
    def test_recomputes_when_sources_change(self):
        price = StateVar(10)
        quantity = StateVar(2)
        total = ComputedState(price, quantity, converter=lambda p, q: p * q)

        assert total.value == 20

        price.set_value(7)
        assert total.value == 14

        quantity.set_value(3)
        assert total.value == 21

    def test_rejects_non_observable_sources(self):
        with pytest.raises(TypeError, match="argumento 1"):
            ComputedState(1, converter=lambda value: value)

        with pytest.raises(TypeError, match="se esperaba un estado"):
            ComputedState(StateVar(1), object(), converter=lambda *values: None)

    def test_dispose_detaches_sources_and_is_idempotent(self):
        source = StateVar(1)
        computed = ComputedState(source, converter=lambda value: value * 10)

        computed.dispose()
        source.set_value(5)

        assert computed.value == 10  # no longer updated

        computed.dispose()  # second call must be a no-op
        assert computed.value == 10


class TestChainedState:
    def test_reemits_current_value_when_dependency_emits(self):
        trigger = Event[[int]]()
        chained = ChainedState(trigger, value="x")
        seen = []
        chained.connect(seen.append)

        trigger.emit(1)
        trigger.emit(2)

        assert seen == ["x", "x"]


class TestRemember:
    def test_returns_same_event(self):
        event = Event[[int]]()

        wrapped = Remember(event)

        assert wrapped is event

    def test_drops_consecutive_identical_emissions(self):
        event = Remember(Event[[int]]())
        seen = []
        event.connect(seen.append)

        event.emit(1)
        event.emit(1)
        event.emit(2)
        event.emit(2)
        event.emit(1)

        assert seen == [1, 2, 1]

    def test_distinguishes_args_and_kwargs(self):
        event = Remember(Event[[int, int]]())
        seen = []
        event.connect(lambda a, b: seen.append((a, b)))

        event.emit(1, 2)
        event.emit(2, 1)
        event.emit(2, 1)

        assert seen == [(1, 2), (2, 1)]


class TestStatusHolder:
    def test_reads_and_writes_without_emitting(self):
        holder = StatusHolder("a")

        assert holder.value == "a"
        holder.write("b")
        assert holder.value == "b"


class TestSilencedSignal:
    def test_silences_during_block_and_restores_after(self):
        event = Event[[int]]()
        seen = []
        event.connect(seen.append)

        with SilencedSignal(event):
            event.emit(1)

        event.emit(2)

        assert seen == [2]

    def test_restores_emitter_even_on_exception(self):
        event = Event[[int]]()
        seen = []
        event.connect(seen.append)

        with pytest.raises(RuntimeError):
            with SilencedSignal(event):
                raise RuntimeError("boom")

        event.emit(3)

        assert seen == [3]


def test_remember_of_state_var():
    state = Remember(StateVar(0))
    seen = []
    state.connect(seen.append)

    state.set_value(1)
    state.set_value(1)
    state.set_value(2)

    assert seen == [1, 2]
