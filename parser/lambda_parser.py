from __future__ import annotations

import ast
import textwrap
import tokenize
from dataclasses import dataclass

from .lexer import Lexer


@dataclass(frozen=True, slots=True)
class SourcePosition:
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class LambdaExpression:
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
    source: str
    lambdas: tuple[LambdaExpression, ...]


def parse_parameters(source: str) -> tuple[str, ...]:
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


def parse(source: str) -> ParsedSource:
    tokens = Lexer(source).tokenize()
    lambdas: list[LambdaExpression] = []

    for index, token in enumerate(tokens):
        if token.type != tokenize.OP or token.value != "{":
            continue

        stack = ["{"]
        arrow = None
        closing = None

        for current in tokens[index + 1 :]:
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
            parameters = ()
            body = source[token.end : closing.start]
        else:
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
