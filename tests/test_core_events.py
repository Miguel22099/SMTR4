"""Tests for ``SMTR4.core.events``."""

from __future__ import annotations

import pytest

from SMTR4.core.events import Event, Holder, MessageEvent, SimpleEvent, Transaction


class TestEvent:
    def test_connect_and_emit_forward_args_and_kwargs(self):
        event = Event[[int, str]]()
        received = []
        event.connect(lambda number, name, *, loud=False: received.append((number, name, loud)))

        event.emit(1, "a", loud=True)

        assert received == [(1, "a", True)]

    def test_disconnect_removes_listener(self):
        event = Event[[int]]()
        calls = []

        def listener(value: int) -> None:
            calls.append(value)

        event.connect(listener)
        event.emit(1)
        event.disconnect(listener)
        event.emit(2)

        assert calls == [1]

    def test_disconnect_missing_listener_is_noop(self):
        event = Event[[int]]()
        event.disconnect(lambda value: None)  # must not raise

    def test_disconnect_all_clears_listeners(self):
        event = Event[[int]]()
        calls = []
        event.connect(calls.append)
        event.connect(calls.append)

        event.disconnect_all()
        event.emit(1)

        assert calls == []

    def test_emit_uses_listener_snapshot(self):
        event = Event[[int]]()
        calls = []

        def once(value: int) -> None:
            calls.append(value)
            event.disconnect(once)

        event.connect(once)
        event.emit(1)
        event.emit(2)

        assert calls == [1]

    def test_connect_cast_converts_arguments(self):
        event = Event[[int]]()
        received = []

        slot = event.connect_cast(received.append, lambda value: str(value))

        event.emit(5)
        assert received == ["5"]

        event.disconnect(slot)
        event.emit(6)
        assert received == ["5"]


class TestMessageEvent:
    def test_single_value_emits_holder(self):
        event = MessageEvent[int]()
        received = []
        event.connect(received.append)

        event.emit(42)

        assert received == [Holder(42)]

    def test_multiple_values_emit_tuple_holder(self):
        event = MessageEvent[tuple[int, str]]()
        received = []
        event.connect(received.append)

        event.emit(1, "a")

        assert received == [Holder((1, "a"))]

    def test_zero_values_emit_empty_tuple(self):
        event = MessageEvent[tuple[()]]()
        received = []
        event.connect(received.append)

        event.emit()

        assert received == [Holder(())]

    def test_transact_sends_reply_callback(self):
        event = MessageEvent[str, [int]]()
        replies = []

        def listener(message: Holder[str] | Transaction[str, [int]]) -> None:
            assert isinstance(message, Transaction)
            message.respond(len(message.value))

        event.connect(listener)
        event.transact("hello", replies.append)

        assert replies == [5]

    def test_disconnect_and_disconnect_all(self):
        event = MessageEvent[int]()
        calls = []

        def listener(message: Holder[int]) -> None:
            calls.append(message.value)

        event.connect(listener)
        event.disconnect(listener)
        event.emit(1)

        event.connect(listener)
        event.disconnect_all()
        event.emit(2)

        assert calls == []


class TestSimpleEvent:
    def test_emit_calls_listeners_with_value(self):
        event = SimpleEvent[int]()
        received = []
        event.connect(received.append)

        event.emit(10)

        assert received == [10]

    def test_trigger_emits_instance_and_returns_result(self):
        changed = SimpleEvent[object]()

        class Model:
            def __init__(self, value: int) -> None:
                self.value = value

            @changed.trigger
            def update(self, value: int, *, scale: int = 1) -> int:
                self.value = value * scale
                return self.value

        model = Model(1)
        emitted = []
        changed.connect(emitted.append)

        result = model.update(5, scale=2)

        assert result == 10
        assert emitted == [model]
        assert model.value == 10

    def test_disconnect(self):
        event = SimpleEvent[int]()
        calls = []

        def listener(value: int) -> None:
            calls.append(value)

        event.connect(listener)
        event.disconnect(listener)
        event.emit(1)
        event.disconnect(listener)  # missing -> no-op

        assert calls == []


def test_transaction_and_holder_are_frozen():
    def respond() -> None:
        return None

    transaction = Transaction(1, respond)
    holder = Holder(2)

    with pytest.raises(AttributeError):
        transaction.value = 3  # type: ignore[misc]
    with pytest.raises(AttributeError):
        holder.value = 4  # type: ignore[misc]
