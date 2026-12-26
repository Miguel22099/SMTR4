"""Tests for the ``SMTR4.parser`` package (extended lambdas, compiler, importer)."""

from __future__ import annotations

import importlib
import importlib.util
import json
import struct
import sys
import types
from pathlib import Path

import pytest

from SMTR4.parser.compiler import Compiler
from SMTR4.parser.importer import SMTR4Finder, SMTR4Loader, install
from SMTR4.parser.lambda_parser import (
    LambdaExpression,
    ParsedSource,
    SourcePosition,
    parse,
    parse_parameters,
)
from SMTR4.parser.lexer import Lexer, LexToken
from SMTR4.parser.stub_generator import StubGenerator
from SMTR4.parser.transformer import Transformer


class TestLexer:
    def test_tokens_have_absolute_offsets(self):
        source = "x = 1\ny = 2\n"
        tokens = Lexer(source).tokenize()

        x = next(token for token in tokens if token.value == "x")
        y = next(token for token in tokens if token.value == "y")

        assert (x.type, x.start, x.end) == (1, 0, 1)  # tokenize.NAME == 1
        assert (y.start, y.end) == (6, 7)
        assert isinstance(x, LexToken)

    def test_unterminated_string_raises_syntax_error_with_position(self):
        with pytest.raises(SyntaxError, match="línea"):
            Lexer("x = '''unterminated\n").tokenize()


class TestParseParameters:
    def test_accepts_simple_parameters(self):
        assert parse_parameters("") == ()
        assert parse_parameters("x") == ("x",)
        assert parse_parameters("x, y, z") == ("x", "y", "z")

    @pytest.mark.parametrize(
        "source",
        [
            "x=1",
            "*args",
            "**kwargs",
            "x, /",
            "x, *, y",
        ],
    )
    def test_rejects_defaults_star_args_and_kwonly(self, source):
        with pytest.raises(SyntaxError, match="Solo se admiten parámetros simples"):
            parse_parameters(source)


class TestParse:
    def test_parses_single_lambda(self):
        source = "{x -> x + 1}"
        result = parse(source)

        assert isinstance(result, ParsedSource)
        assert result.source == source
        assert len(result.lambdas) == 1

        expression = result.lambdas[0]
        assert isinstance(expression, LambdaExpression)
        assert expression.parameters == ("x",)
        assert expression.body == "x + 1"
        assert expression.position == SourcePosition(0, len(source))
        assert (expression.start, expression.end) == (0, len(source))

    def test_parses_multiple_lambdas(self):
        source = "a = {x -> x + 1}\nb = {y -> {z -> y + z}}"
        result = parse(source)

        assert [item.parameters for item in result.lambdas] == [("x",), ("y",), ("z",)]
        outer, nested = result.lambdas[1], result.lambdas[2]
        assert outer.start < nested.start
        assert nested.end < outer.end
        assert outer.body == "{z -> y + z}"

    def test_dedents_multiline_body(self):
        source = "{x ->\n    x + 1\n}"
        result = parse(source)

        assert result.lambdas[0].body == "x + 1"

    def test_masks_fstrings(self):
        assert parse('text = f"{value}"').lambdas == ()
        assert parse('text = f"{a} and {b}"').lambdas == ()
        assert parse("text = t\"{value}\"").lambdas == ()

    def test_braces_inside_fstring_are_not_dict_literals(self):
        source = 'text = f"{ {1: 2} }"'
        assert parse(source).lambdas == ()

    def test_rejects_dict_or_set_literal_with_line_number(self):
        with pytest.raises(SyntaxError, match="no están soportados"):
            parse("{'a': 1}")

        with pytest.raises(SyntaxError, match=r"línea 2"):
            parse("x = 1\n{1, 2}\n")

    def test_rejects_mismatched_delimiters(self):
        with pytest.raises(SyntaxError, match="Delimitadores incompatibles"):
            parse("{x -> (x]}")

    def test_unclosed_brace_raises_syntax_error(self):
        with pytest.raises(SyntaxError, match="línea"):
            parse("{x -> x")

    def test_lambda_answer_with_dict_in_body_is_parsed_as_body(self):
        # The parser records the outer lambda; its body is kept verbatim.
        result = parse("{x -> dict(a=x)}")

        assert result.lambdas[0].body == "dict(a=x)"


class TestTransformer:
    @staticmethod
    def _run(source: str) -> dict:
        namespace: dict = {}
        exec(Transformer().transform(source), namespace)
        return namespace

    def test_transforms_lambda_into_function(self):
        transformed = Transformer().transform("double = {x -> x * 2}\nresult = double(21)\n")

        assert "->" not in transformed
        assert "__extended_lambda_0" in transformed
        assert self._run("double = {x -> x * 2}\nresult = double(21)\n")["result"] == 42

    def test_nested_lambdas(self):
        source = "add = {x -> {y -> x + y}}\nresult = add(2)(3)\n"
        transformed = Transformer().transform(source)
        namespace = self._run(source)

        assert namespace["result"] == 5
        assert "__extended_lambda_0" in namespace
        assert "__extended_lambda_0" in transformed
        assert "__extended_lambda_1" in transformed

    def test_multiple_lambdas_in_one_expression(self):
        source = "result = {x -> x + 1}(1) + {x -> x * 2}(5)\n"

        assert self._run(source)["result"] == 12

    def test_lambda_with_multiple_parameters(self):
        source = "add = {x, y -> x + y}\nresult = add(1, 2)\n"

        assert self._run(source)["result"] == 3

    def test_lambda_in_class_body(self):
        source = "class A:\n    f = {x -> x + 1}\nresult = A.f(2)\n"

        assert self._run(source)["result"] == 3

    def test_lambda_in_function_body(self):
        source = "def outer():\n    return {x -> x + 2}\nresult = outer()(3)\n"

        assert self._run(source)["result"] == 5

    def test_generated_name_avoids_existing_identifier(self):
        source = "__extended_lambda_0 = 1\nresult = {x -> x + 10}(5)\n"
        transformed = Transformer().transform(source)
        namespace = self._run(source)

        assert "__extended_lambda_1" in transformed
        assert namespace["__extended_lambda_0"] == 1
        assert namespace["result"] == 15

    def test_async_body_generates_async_function(self):
        source = "async def main(x):\n    helper = {v -> await v}\n    return helper\n"
        transformed = Transformer().transform(source)

        assert "async def __extended_lambda_0(" in transformed
        compile(transformed, "<test>", "exec")

    def test_async_comprehension_is_detected(self):
        source = "f = {xs -> [x async for x in xs]}\n"
        transformed = Transformer().transform(source)

        assert "async def __extended_lambda_0(" in transformed

    def test_empty_lambda_raises(self):
        with pytest.raises(SyntaxError, match="Lambda vacía"):
            Transformer().transform("{x -> }")

    def test_parse_errors_propagate(self):
        with pytest.raises(SyntaxError, match="no están soportados"):
            Transformer().transform("{'a': 1}")

    def test_counter_produces_distinct_names(self):
        transformer = Transformer()
        first = transformer.transform("{x -> x}")
        second = transformer.transform("{x -> x}")

        assert "__extended_lambda_0" in first
        assert "__extended_lambda_1" in second


class TestCompiler:
    def test_compile_returns_executable_code(self):
        code = Compiler().compile("result = {x -> x + 1}(4)\n", "sample.pykt")
        namespace: dict = {}
        exec(code, namespace)

        assert code.co_filename == "sample.pykt"
        assert namespace["result"] == 5

    def test_syntax_errors_propagate(self):
        with pytest.raises(SyntaxError):
            Compiler().compile("{'a': 1}", "sample.pykt")


class TestStubGenerator:
    def test_generates_stub_for_extended_lambda_assignment(self):
        source = (
            "from __future__ import annotations\n"
            "add = {x, y -> x + y}\n"
            "other = add(1, 2)\n"
        )

        stub = StubGenerator().generate(source)

        assert "add: Callable[..., Any]" in stub
        assert stub.startswith("from __future__ import annotations\n")
        assert stub.index("from collections.abc import Callable") < stub.index(
            "from typing import Any"
        )
        assert stub.index("from __future__ import annotations") < stub.index(
            "from collections.abc import Callable"
        )
        assert "other" not in stub

    def test_does_not_duplicate_existing_imports(self):
        source = (
            "from collections.abc import Callable\n"
            "from typing import Any\n"
            "add = {x -> x}\n"
        )

        stub = StubGenerator().generate(source)

        assert stub.count("from collections.abc import Callable") == 1
        assert stub.count("from typing import Any") == 1
        assert "add: Callable[..., Any]" in stub

    def test_function_stubs(self):
        source = (
            "def f(a: int, b: str = 'x', *args: float, c: bool, **kwargs: object) -> int:\n"
            "    return a\n"
            "async def fetch(x: int) -> int:\n"
            "    return x\n"
        )

        stub = StubGenerator().generate(source)

        assert "def f(" in stub
        assert "-> int: ..." in stub
        assert "async def fetch(x: int) -> int: ..." in stub
        assert "return" not in stub

    def test_class_stub(self):
        source = (
            "class A(Base, metaclass=Meta):\n"
            "    value: int\n"
            "    def method(self, x: int) -> None:\n"
            "        return None\n"
            "    f = {x -> x}\n"
        )

        stub = StubGenerator().generate(source)

        assert "class A(Base, metaclass=Meta):" in stub
        assert "    value: int" in stub
        assert "    def method(self, x: int) -> None: ..." in stub
        assert "    f: Callable[..., Any]" in stub
        assert "__extended_lambda" not in stub

    def test_empty_class_stub(self):
        stub = StubGenerator().generate("class Empty:\n    pass\n")

        assert "class Empty:" in stub
        assert "    ..." in stub

    def test_type_alias_and_imports_are_preserved(self):
        source = "import os\nfrom pathlib import Path\ntype Number = int\n"

        stub = StubGenerator().generate(source)

        assert "import os" in stub
        assert "from pathlib import Path" in stub
        assert "type Number = int" in stub

    def test_ann_assign_and_plain_assign(self):
        stub = StubGenerator().generate("x: int\nplain = 1\n")

        assert "x: int" in stub
        assert "plain" not in stub

    def test_top_level_pass(self):
        assert "..." in StubGenerator().generate("pass\n")

    def test_generator_can_be_reused(self):
        generator = StubGenerator()
        first = generator.generate("add = {x -> x}\n")
        second = generator.generate("only: int\n")

        assert "Callable" in first
        assert "Callable" not in second


class TestImporter:
    def test_install_registers_finder_once(self):
        original = list(sys.meta_path)
        try:
            install()
            install()
            finders = [item for item in sys.meta_path if isinstance(item, SMTR4Finder)]
            assert len(finders) == 1
            assert isinstance(sys.meta_path[0], SMTR4Finder)
        finally:
            sys.meta_path[:] = original

    def test_finder_locates_module_and_package(self, tmp_path):
        module_path = tmp_path / "mymod.pykt"
        module_path.write_text("VALUE = 1\n", encoding="utf-8")

        package_dir = tmp_path / "mypkg"
        package_dir.mkdir()
        package_init = package_dir / "__init__.pykt"
        package_init.write_text("VALUE = 2\n", encoding="utf-8")

        finder = SMTR4Finder()

        module_spec = finder.find_spec("mymod", [str(tmp_path)])
        assert module_spec is not None
        assert isinstance(module_spec.loader, SMTR4Loader)
        assert module_spec.origin == str(module_path)
        assert module_spec.submodule_search_locations is None

        package_spec = finder.find_spec("mypkg", [str(tmp_path)])
        assert package_spec is not None
        assert package_spec.origin == str(package_init)
        assert package_spec.submodule_search_locations == [str(package_dir)]
        assert isinstance(package_spec.loader, SMTR4Loader)

        assert finder.find_spec("missing", [str(tmp_path)]) is None

    def test_loader_executes_compiles_caches_and_writes_stub(self, tmp_path):
        path = tmp_path / "cached.pykt"
        path.write_text(
            "double = {x -> x * 2}\nVALUE = double(21)\n", encoding="utf-8"
        )
        loader = SMTR4Loader(path)
        module = types.ModuleType("cached")

        loader.exec_module(module)

        assert module.VALUE == 42
        assert module.__file__ == str(path)

        cache_path = tmp_path / "__pycache__" / f"cached.{sys.implementation.cache_tag}.smtr4.pyc"
        assert cache_path.exists()
        assert module.__cached__ == str(cache_path)

        data = cache_path.read_bytes()
        assert data[:4] == importlib.util.MAGIC_NUMBER
        header_size = struct.unpack(">I", data[4:8])[0]
        header = json.loads(data[8 : 8 + header_size])
        assert header["cache_version"] == SMTR4Loader.CACHE_VERSION
        assert "source_hash" in header

        stub_path = path.with_suffix(".pyi")
        assert stub_path.exists()
        assert "double: Callable[..., Any]" in stub_path.read_text(encoding="utf-8")

    def test_loader_cache_hit_and_invalidation(self, tmp_path):
        path = tmp_path / "cached.pykt"
        source = b"VALUE = {x -> x + 1}(1)\n"
        path.write_bytes(source)

        loader = SMTR4Loader(path)
        module = types.ModuleType("cached")
        loader.exec_module(module)
        assert module.VALUE == 2

        cache_path = loader._cache_path()
        source_hash = loader._source_hash(source)
        code = loader._load_cache(cache_path, source_hash)
        assert isinstance(code, types.CodeType)
        assert loader._load_cache(cache_path, "different-hash") is None

        loader.CACHE_VERSION = 999
        assert loader._load_cache(cache_path, source_hash) is None

        # Corrupt cache is ignored and rewritten.
        fresh = SMTR4Loader(path)
        cache_path.write_bytes(b"not a valid pyc")
        module2 = types.ModuleType("cached")
        fresh.exec_module(module2)
        assert module2.VALUE == 2
        assert fresh._load_cache(cache_path, source_hash) is not None

    def test_loader_detects_source_changes(self, tmp_path):
        path = tmp_path / "changing.pykt"
        path.write_text("VALUE = 1\n", encoding="utf-8")
        loader = SMTR4Loader(path)
        first = types.ModuleType("changing")
        loader.exec_module(first)
        assert first.VALUE == 1

        path.write_text("VALUE = 2\n", encoding="utf-8")
        second = types.ModuleType("changing")
        SMTR4Loader(path).exec_module(second)
        assert second.VALUE == 2

    def test_loader_does_not_overwrite_existing_stub(self, tmp_path):
        path = tmp_path / "stubbed.pykt"
        path.write_text("VALUE = 1\n", encoding="utf-8")
        stub = path.with_suffix(".pyi")
        stub.write_text("CUSTOM", encoding="utf-8")

        SMTR4Loader(path).exec_module(types.ModuleType("stubbed"))

        assert stub.read_text(encoding="utf-8") == "CUSTOM"

    def test_import_hook_end_to_end(self, tmp_path, monkeypatch):
        module_path = tmp_path / "smtr4_e2e_demo.pykt"
        module_path.write_text(
            "triple = {x -> x * 3}\nVALUE = triple(7)\n", encoding="utf-8"
        )

        monkeypatch.setattr(sys, "meta_path", [SMTR4Finder(), *sys.meta_path])
        monkeypatch.syspath_prepend(str(tmp_path))
        sys.modules.pop("smtr4_e2e_demo", None)

        try:
            module = importlib.import_module("smtr4_e2e_demo")
            assert module.VALUE == 21
            assert module.__file__ == str(module_path)
        finally:
            sys.modules.pop("smtr4_e2e_demo", None)
