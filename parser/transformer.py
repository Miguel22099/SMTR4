"""Rewrite extended ``{params -> body}`` lambdas into plain functions."""

from __future__ import annotations

import ast
from dataclasses import dataclass

from .lambda_parser import LambdaExpression, parse


@dataclass(slots=True)
class Transformer:
    """Turn each extended lambda into a hoisted ``__extended_lambda_*`` def."""

    counter: int = 0

    def _name(self, source: str) -> str:
        while True:
            name = f"__extended_lambda_{self.counter}"
            self.counter += 1

            if name not in source:
                return name

    def _is_async(self, body: list[ast.stmt]) -> bool:
        class AsyncFinder(ast.NodeVisitor):
            """Detect async syntax without descending into nested functions/lambdas."""

            found = False

            def visit_Await(self, node: ast.Await) -> None:
                self.found = True

            def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
                self.found = True
                self.generic_visit(node)

            def visit_AsyncWith(self, node: ast.AsyncWith) -> None:
                self.found = True
                self.generic_visit(node)

            def visit_comprehension(self, node: ast.comprehension) -> None:
                if node.is_async:
                    self.found = True

                self.generic_visit(node)

            def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
                pass

            visit_AsyncFunctionDef = visit_FunctionDef

            def visit_Lambda(self, node: ast.Lambda) -> None:
                pass

        finder = AsyncFinder()

        for statement in body:
            finder.visit(statement)

        return finder.found

    def transform(self, source: str) -> str:
        """Rewrite every extended lambda into a hoisted function and return the new source."""
        parsed = parse(source)

        # Procesamos únicamente las lambdas exteriores.
        outer: list[LambdaExpression] = []

        for block in sorted(
            parsed.lambdas,
            key=lambda item: item.position.start,
        ):
            if not any(
                parent.position.start < block.position.start
                and block.position.end < parent.position.end
                for parent in outer
            ):
                outer.append(block)

        generated: dict[str, ast.FunctionDef] = {}
        replacements: list[tuple[int, int, str]] = []

        for block in outer:
            name = self._name(source)

            # Transformación recursiva de lambdas anidadas.
            body_source = self.transform(block.body)
            body_tree = ast.parse(body_source)

            if not body_tree.body:
                raise SyntaxError("Lambda vacía")

            body = body_tree.body
            # An extended lambda evaluates its body: a trailing expression is
            # the result, just like a regular ``lambda``.
            if isinstance(body[-1], ast.Expr):
                body[-1] = ast.Return(value=body[-1].value)

            args = ast.arguments(
                posonlyargs=[],
                args=[ast.arg(arg=parameter) for parameter in block.parameters],
                vararg=None,
                kwonlyargs=[],
                kw_defaults=[],
                kwarg=None,
                defaults=[],
            )

            function_type = (
                ast.AsyncFunctionDef if self._is_async(body) else ast.FunctionDef
            )

            function = function_type(
                name=name,
                args=args,
                body=body,
                decorator_list=[],
            )

            generated[name] = ast.fix_missing_locations(function)

            replacements.append(
                (
                    block.position.start,
                    block.position.end,
                    name,
                )
            )

        # Sustitución de derecha a izquierda.
        for start, end, name in reversed(replacements):
            source = source[:start] + f"({name})" + source[end:]

        tree = ast.parse(source)

        self._inject(tree.body, generated)

        return ast.unparse(ast.fix_missing_locations(tree))

    def _inject(
        self,
        statements: list[ast.stmt],
        generated: dict[str, ast.FunctionDef],
    ) -> None:
        result: list[ast.stmt] = []

        for statement in statements:
            # Procesar primero los ámbitos internos.
            self._process_nested(statement, generated)

            finder = _PlaceholderFinder(generated)
            finder.visit(statement)

            for name in finder.names:
                result.append(generated[name])

            result.append(statement)

        statements[:] = result

    def _process_nested(
        self,
        node: ast.AST,
        generated: dict[str, ast.FunctionDef],
    ) -> None:
        processor = _NestedScopeProcessor(self, generated)
        processor.visit(node)


class _PlaceholderFinder(ast.NodeVisitor):
    def __init__(
        self,
        generated: dict[str, ast.FunctionDef],
    ):
        self.generated = generated
        self.names: list[str] = []

    def visit_Name(self, node: ast.Name) -> None:
        if (
            isinstance(node.ctx, ast.Load)
            and node.id in self.generated
            and node.id not in self.names
        ):
            self.names.append(node.id)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        # No entrar en el cuerpo de funciones anidadas.
        for decorator in node.decorator_list:
            self.visit(decorator)

        self.visit(node.args)

        if node.returns is not None:
            self.visit(node.returns)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        for decorator in node.decorator_list:
            self.visit(decorator)

        for base in node.bases:
            self.visit(base)

        for keyword in node.keywords:
            self.visit(keyword.value)


class _NestedScopeProcessor(ast.NodeTransformer):
    def __init__(
        self,
        transformer: Transformer,
        generated: dict[str, ast.FunctionDef],
    ):
        self.transformer = transformer
        self.generated = generated

    def visit_FunctionDef(self, node: ast.FunctionDef):
        self.transformer._inject(node.body, self.generated)
        return node

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node: ast.ClassDef):
        self.transformer._inject(node.body, self.generated)
        return node


__all__ = ["Transformer"]
