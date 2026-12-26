"""Tests for miscellaneous ``SMTR4.core`` modules."""

from __future__ import annotations

import random

import pytest

from SMTR4.core.collections import MutableList
from SMTR4.core.converters import (
    Caster,
    Converter,
    Interval,
    Pipe,
    Safe_float,
    Safe_int,
    coerce_in,
    safe_convert,
)
from SMTR4.core.decorators import (
    Object,
    after_call,
    after_init,
    before_init,
    debug,
    frozen,
    garbage_collector,
    init_fields,
    intercept_method_call,
    intercept_methods,
    intercept_return,
    partial_frozen,
)
from SMTR4.core.events import Event
from SMTR4.core.filters import Filter, TextFilter
from SMTR4.core.functional import (
    abs_path,
    first,
    flatten,
    money_format,
    percentage_format,
    remove_duplicates,
)
from SMTR4.core.generators import Counter, ID_Generator, Name_Generator, Phone_Generator
from SMTR4.definitions import IllegalExpression, Null


class TestConverters:
    def test_safe_convert_returns_converted_or_default(self):
        assert safe_convert(int, "12") == 12
        assert safe_convert(int, "nope") is Null
        assert safe_convert(int, "nope", 0) == 0

    def test_converter_callable(self):
        assert Converter(int)("7") == 7
        assert Converter(int)("x") is Null
        assert Converter(int)("x", -1) == -1
        assert Safe_int("3") == 3
        assert Safe_float("2.5") == 2.5

    def test_caster_passes_through_target_type(self):
        calls = []

        def to_str(value: int) -> str:
            calls.append(value)
            return str(value)

        caster = Caster(str, to_str)
        assert caster("already") == "already"
        assert calls == []
        assert caster(5) == "5"
        assert calls == [5]

    def test_pipe_chains_calls(self):
        assert Pipe(lambda value: value * 2)(3) == 6

        pipeline = Pipe(lambda value: (value, value + 1)) | (lambda a, b: a * b)
        assert pipeline(3) == 12

        text = Pipe(lambda value: value * 2) | str
        assert text(4) == "8"

    def test_interval_contains_and_fit(self):
        interval = Interval(0, 10)

        assert 0 in interval
        assert 10 in interval
        assert 5 in interval
        assert -1 not in interval
        assert 11 not in interval
        assert "5" not in interval
        assert 5.0 not in interval

        assert interval.fit_interval(-2) == 0
        assert interval.fit_interval(5) == 5
        assert interval.fit_interval(20) == 10

    def test_coerce_in(self):
        assert coerce_in(-1, 0, 10) == 0
        assert coerce_in(5, 0, 10) == 5
        assert coerce_in(11, 0, 10) == 10


class TestTextFilters:
    def test_chain_is_immutable(self):
        letters = TextFilter().Allowed("abc")
        no_b = letters.Denied("b")

        assert letters("abcb") == "abcb"
        assert no_b("abcb") == "ac"

    def test_allowed_and_denied(self):
        assert TextFilter().Allowed("0123456789")("a1b2") == "12"
        assert TextFilter().Denied("0123456789")("a1b2") == "ab"

    def test_unique_keeps_first_occurrence_of_each_listed_char(self):
        assert TextFilter().Allowed("0123456789.").Unique(".")("1.2.3") == "1.23"

    def test_at_start_and_at_end_protect_edge_character(self):
        assert TextFilter().AtStart("-")("--12-3") == "-123"
        assert TextFilter().AtEnd(".")("1..2.") == "12."

    def test_empty_text_is_preserved(self):
        assert TextFilter().AtStart("-")("") == ""
        assert TextFilter().AtEnd(".")("") == ""

    def test_ready_made_filters(self):
        assert Filter.NumberFilter.value("a12b3") == "123"
        assert Filter.NegativeNumberFilter.value("--1-2a") == "-12"
        assert Filter.DecimalFilter.value("1.2.3") == "1.23"
        assert Filter.DecimalNegativeNumberFilter.value("-1--2.3.4") == "-12.34"
        assert Filter.OnlyTextFilter.value("ab12c") == "abc"


class TestFunctional:
    def test_money_format(self):
        assert money_format(1234) == "$ 1,234"
        assert money_format(1234.6) == "$ 1,235"

    def test_percentage_format(self):
        assert percentage_format(0.5) == "50.00%"
        assert percentage_format(0.1234, 1) == "12.3%"

    def test_remove_duplicates(self):
        assert sorted(remove_duplicates([1, 2, 2, 3, 1])) == [1, 2, 3]

    def test_flatten_is_lazy_iterable(self):
        result = flatten([[1, 2], [3], []])

        assert iter(result) is result
        assert list(result) == [1, 2, 3]

    def test_abs_path(self):
        assert abs_path("/tmp/dir/file.py", "data.json") == "/tmp/dir/data.json"

    def test_first(self):
        assert first([1, 2, 3, 4], lambda value: value % 2 == 0) == 2
        assert first([1, 3], lambda value: value % 2 == 0) is None


class TestGenerators:
    def test_id_generator_is_monotonic_and_callable(self):
        generator = ID_Generator(begin=5)

        assert generator.next() == 5
        assert generator() == 6
        assert generator.next() == 7

    def test_id_generator_rejects_negative_begin(self):
        with pytest.raises(ValueError, match="greater than zero"):
            ID_Generator(begin=-1)

    def test_name_generator_seeded_is_reproducible(self):
        first_gen = Name_Generator(seed=random.Random(42))
        second_gen = Name_Generator(seed=random.Random(42))

        values = [first_gen.first_name(), first_gen.last_name(), first_gen.full_name()]
        assert values == [
            second_gen.first_name(),
            second_gen.last_name(),
            second_gen.full_name(),
        ]
        assert values[0] in Name_Generator.NAMES
        assert values[1] in Name_Generator.LAST_NAMES

        parts = values[2].split()
        assert len(parts) == 3
        assert parts[0] in Name_Generator.NAMES
        assert parts[1] in Name_Generator.LAST_NAMES
        assert parts[2] in Name_Generator.LAST_NAMES

    def test_phone_generator(self):
        generator = Phone_Generator(seed=random.Random(1))

        phone = generator.generate()
        assert len(phone) == 10
        assert phone.startswith("3")
        assert phone.isdigit()

        many = generator.generate_many(3)
        assert len(many) == 3
        assert all(len(item) == 10 and item.startswith("3") for item in many)

    def test_counter_wraps_and_emits_finished(self):
        counter = Counter(begin=0, finish=3)
        finished = []
        counter.on_finish(lambda: finished.append(True))

        assert [counter.count() for _ in range(5)] == [1, 2, 3, 1, 2]
        assert finished == [True]

    def test_counter_starts_again_from_begin_after_finish(self):
        counter = Counter(begin=1, finish=3)

        assert [counter.count() for _ in range(4)] == [1, 2, 3, 2]

    def test_counter_without_limit(self):
        counter = Counter(begin=0, finish=-1)

        assert [counter.count() for _ in range(3)] == [1, 2, 3]

    def test_counter_rejects_invalid_finish(self):
        with pytest.raises(ValueError, match="greater than begin"):
            Counter(begin=2, finish=2)
        with pytest.raises(ValueError, match="greater than begin"):
            Counter(begin=2, finish=1)


class TestDecorators:
    def test_intercept_method_call_runs_after(self):
        seen = []

        class Service:
            @intercept_method_call(lambda self: seen.append(("after", self)))
            def work(self, value: int) -> int:
                seen.append(("call", value))
                return value * 2

        service = Service()
        assert service.work(4) == 8
        assert seen == [("call", 4), ("after", service)]

    def test_intercept_method_call_without_action(self):
        class Service:
            @intercept_method_call()
            def work(self, value: int) -> int:
                return value + 1

        assert Service().work(1) == 2

    def test_intercept_return(self):
        results = []

        @intercept_return(results.append)
        def add(a: int, b: int) -> int:
            return a + b

        assert add(2, 3) == 5
        assert results == [5]

    def test_intercept_methods_emits_and_preserves_result(self):
        @intercept_methods("add", "missing_method", "constant", "touch", event_name="_event")
        class Bag:
            constant = 5

            def __init__(self) -> None:
                self._event = Event[[object]]()
                self.items: list[int] = []
                self.events = 0
                self._event.connect(self._count)

            def _count(self, _: object) -> None:
                self.events += 1

            def add(self, item: int) -> int:
                self.items.append(item)
                return len(self.items)

            def touch(self) -> str:
                return "touched"

        bag = Bag()

        assert bag.add(10) == 1
        assert bag.touch() == "touched"
        assert bag.events == 2
        assert bag.constant == 5

    def test_intercept_methods_default_event_name(self):
        @intercept_methods("bump")
        class Counter:
            def __init__(self) -> None:
                self._event = Event[[object]]()
                self.calls = 0
                self._event.connect(lambda _: setattr(self, "calls", self.calls + 1))

            def bump(self) -> None:
                return None

        counter = Counter()
        counter.bump()
        assert counter.calls == 1

    def test_frozen_binds_arguments(self):
        def add(a: int, b: int = 0) -> int:
            return a + b

        deferred = frozen(add)(2, b=3)
        assert deferred() == 5

    def test_partial_frozen_leaves_first_argument_open(self):
        def describe(name: str, prefix: str, *, punctuation: str) -> str:
            return f"{prefix}{name}{punctuation}"

        deferred = partial_frozen(describe)("Hello, ", punctuation="!")
        assert deferred("World") == "Hello, World!"

    def test_debug_prints_and_returns_result(self, capsys):
        @debug
        def add(a: int, b: int) -> int:
            return a + b

        assert add(1, 2) == 3
        output = capsys.readouterr().out
        assert "Debug: function: add" in output
        assert "args: (1, 2)" in output
        assert "result: 3" in output

    def test_garbage_collector_wraps_transparently(self):
        def add(a: int, b: int) -> int:
            return a + b

        wrapper = garbage_collector(add)
        assert wrapper(1, 2) == 3
        assert wrapper.__name__ == "add"

    def test_after_init_and_before_init_order(self):
        order = []

        def before(instance: object) -> None:
            order.append("before")
            setattr(instance, "_ready", True)

        def after(instance: object) -> None:
            order.append("after")
            assert getattr(instance, "_ready") is True

        @after_init(after)
        @before_init(before)
        class Thing:
            def __init__(self) -> None:
                order.append("init")

        Thing()
        assert order == ["before", "init", "after"]

    def test_after_call_receives_result_and_original_arguments(self):
        seen = []

        def inspect(result: int, a: int, *, b: int) -> None:
            seen.append((result, a, b))

        @after_call(inspect)
        def add(a: int, *, b: int) -> int:
            return a + b

        assert add(2, b=3) == 5
        assert seen == [(5, 2, 3)]

    def test_init_fields(self):
        @init_fields
        class Point:
            x: int
            y: int = 10

        assert (Point(1).x, Point(1).y) == (1, 10)
        assert (Point(1, 2).x, Point(1, 2).y) == (1, 2)
        assert (Point(x=3, y=4).x, Point(x=3, y=4).y) == (3, 4)
        assert (Point(1, y=5).x, Point(1, y=5).y) == (1, 5)
        assert "y" not in Point(1).__dict__ or Point(1).y == 10

    def test_init_fields_errors(self):
        @init_fields
        class Point:
            x: int
            y: int = 10

        with pytest.raises(TypeError, match="acepta como máximo 2"):
            Point(1, 2, 3)
        with pytest.raises(TypeError, match="múltiples valores para 'x'"):
            Point(1, x=2)
        with pytest.raises(TypeError, match="argumento inesperado 'z'"):
            Point(1, z=2)
        with pytest.raises(TypeError, match="Falta el argumento obligatorio: 'x'"):
            Point()

    def test_object_instantiates_no_argument_classes(self):
        class Empty:
            pass

        class OptionalArg:
            def __init__(self, value: int = 7) -> None:
                self.value = value

        instance = Object(Empty)
        assert isinstance(instance, Empty)
        assert Object(OptionalArg).value == 7

    def test_object_rejects_constructors_requiring_arguments(self):
        class NeedsArg:
            def __init__(self, value: int) -> None:
                self.value = value

        with pytest.raises(IllegalExpression):
            Object(NeedsArg)


class TestMutableList:
    def test_initial_data_and_event_emissions(self):
        mutable = MutableList([1, 2])
        snapshots = []

        def listener(value: MutableList[int]) -> None:
            snapshots.append(list(value))

        mutable.contentChanged.connect(listener)

        mutable.append(3)
        mutable.extend([4, 5])
        mutable.insert(0, 0)
        mutable.remove(4)
        mutable.pop()
        mutable.reverse()
        mutable.sort()
        mutable[0] = -1
        del mutable[0]
        mutable += [9]
        mutable *= 2
        mutable.clear()

        assert snapshots[0] == [1, 2, 3]
        assert snapshots[1] == [1, 2, 3, 4, 5]
        assert snapshots[2] == [0, 1, 2, 3, 4, 5]
        assert snapshots[3] == [0, 1, 2, 3, 5]
        assert snapshots[4] == [0, 1, 2, 3]
        assert snapshots[5] == [3, 2, 1, 0]
        assert snapshots[6] == [0, 1, 2, 3]
        assert snapshots[7] == [-1, 1, 2, 3]
        assert snapshots[8] == [1, 2, 3]
        assert snapshots[9] == [1, 2, 3, 9]
        assert snapshots[10] == [1, 2, 3, 9, 1, 2, 3, 9]
        assert snapshots[11] == []

    def test_construction_without_data_is_empty(self):
        mutable = MutableList()
        received = []
        mutable.contentChanged.connect(received.append)

        assert mutable == []
        mutable.append(1)
        assert received == [mutable]

    def test_content_changed_is_read_only_property(self):
        mutable = MutableList()
        with pytest.raises(AttributeError):
            mutable.contentChanged = Event()  # type: ignore[misc]
