"""Locate extended ``{params -> body}`` lambdas inside Python source."""

from __future__ import annotations

import ast
import textwrap
import tokenize
from dataclasses import dataclass

from .lexer import Lexer, LexToken


@dataclass(frozen=True, slots=True)
class SourcePosition:
    """Inclusive start and exclusive end offsets in the original source."""

    start: int
    end: int


@dataclass(frozen=True, slots=True)
class LambdaExpression:
    """A parsed extended lambda: its parameters, body and source span."""

    parameters: tuple[str, ...]
    body: str
    position: SourcePosition

    @property
    def start(self) -> int:
        return self.position.start

    @property
    def end(self) -> int:
        return self.position.end


@dataclass(frozen=True, slots=True)
class ParsedSource:
    """Original source together with every extended lambda it contains."""

    source: str
    lambdas: tuple[LambdaExpression, ...]


def parse_parameters(source: str) -> tuple[str, ...]:
    """Parse a plain parameter list, rejecting defaults and star-args."""

    tree = ast.parse(f"def __generated({source}):\n    pass")

    function = tree.body[0]
    assert isinstance(function, ast.FunctionDef)

    args = function.args

    if (
        args.posonlyargs
        or args.vararg
        or args.kwonlyargs
        or args.kw_defaults
        or args.kwarg
        or args.defaults
    ):
        raise SyntaxError("Solo se admiten parámetros simples")

    return tuple(arg.arg for arg in args.args)


def _string_mask(tokens: list[LexToken]) -> list[bool]:
    """Mark every token that belongs to an f-string or t-string.

    Both families are masked, delimiters included, so braces inside an
    interpolation are never mistaken for a dict/set literal or an extended
    lambda. The depth counter also covers nested strings.
    """

    starts = {
        getattr(tokenize, "FSTRING_START", -1),
        getattr(tokenize, "TSTRING_START", -1),
    }
    ends = {
        getattr(tokenize, "FSTRING_END", -1),
        getattr(tokenize, "TSTRING_END", -1),
    }

    masked = [False] * len(tokens)
    depth = 0

    for index, token in enumerate(tokens):
        if token.type in starts:
            depth += 1

        elif token.type in ends and depth > 0:
            depth -= 1
            masked[index] = True
            continue

        if depth > 0:
            masked[index] = True

    return masked


def _line_number(source: str, offset: int) -> int:
    """Translate an absolute source offset into a 1-based line number."""

    return source.count("\n", 0, offset) + 1


def parse(source: str) -> ParsedSource:
    """Scan ``source`` for ``{params -> body}`` lambdas, skipping nested ones.

    F-strings and t-strings are left untouched, and a balanced brace group
    without a top-level ``->`` is reported as an unsupported dict/set literal.
    """

    tokens = Lexer(source).tokenize()
    masked = _string_mask(tokens)
    lambdas: list[LambdaExpression] = []

    for index, token in enumerate(tokens):
        if masked[index]:
            continue

        if token.type != tokenize.OP or token.value != "{":
            continue

        stack = ["{"]
        arrow = None
        closing = None

        for offset, current in enumerate(tokens[index + 1 :], start=index + 1):
            if masked[offset]:
                continue

            if current.type != tokenize.OP:
                continue

            value = current.value

            if value in ("(", "[", "{"):
                stack.append(value)

            elif value in (")", "]", "}"):
                if not stack:
                    break

                opening = stack.pop()

                if opening + value not in ("()", "[]", "{}"):
                    raise SyntaxError("Delimitadores incompatibles")

                if not stack:
                    closing = current
                    break

            elif value == "->" and len(stack) == 1 and arrow is None:
                arrow = current

        if closing is None:
            continue

        if arrow is None:
            line = _line_number(source, token.start)

            raise SyntaxError(
                "Los literales de diccionario o conjunto con {} no están "
                f"soportados en .pykt (línea {line}); usá dict(...) o set(...)"
            )

        parameter_source = source[token.end : arrow.start].strip()
        parameters = parse_parameters(parameter_source)
        body = source[arrow.end : closing.start]

        lambdas.append(
            LambdaExpression(
                parameters=parameters,
                body=textwrap.dedent(body).strip("\n"),
                position=SourcePosition(
                    start=token.start,
                    end=closing.end,
                ),
            )
        )

    return ParsedSource(
        source=source,
        lambdas=tuple(lambdas),
    )


__all__ = [
    "LambdaExpression",
    "ParsedSource",
    "SourcePosition",
    "parse",
    "parse_parameters",
]
