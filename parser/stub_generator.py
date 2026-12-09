from __future__ import annotations

import ast

from .transformer import Transformer


class StubGenerator(ast.NodeVisitor):
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.indent = 0
        self.requires_any = False

    def _write(self, source: str) -> None:
        self.lines.append("    " * self.indent + source)

    def generate(self, source: str) -> str:
        transformed = Transformer().transform(source)
        tree = ast.parse(transformed)

        self.lines.clear()
        self.indent = 0
        self.requires_any = False

        self.visit(tree)

        if self.requires_any:
            self.lines.insert(0, "from typing import Any")

        return "\n".join(self.lines) + "\n"

    def visit_Import(self, node: ast.Import) -> None:
        self._write(ast.unparse(node))

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        self._write(ast.unparse(node))

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        if node.name.startswith("__extended_lambda_"):
            return

        self._function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        if node.name.startswith("__extended_lambda_"):
            return

        self._function(node)

    def _function(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        name: str | None = None,
        extended: bool = False,
    ) -> None:
        original_name = node.name
        original_body = node.body

        arguments = [
            *node.args.posonlyargs,
            *node.args.args,
            *node.args.kwonlyargs,
        ]

        if node.args.vararg is not None:
            arguments.append(node.args.vararg)

        if node.args.kwarg is not None:
            arguments.append(node.args.kwarg)

        annotations = [(argument, argument.annotation) for argument in arguments]

        try:
            if name is not None:
                node.name = name

            if extended:
                for argument in arguments:
                    if argument.annotation is None:
                        argument.annotation = ast.Name(
                            id="Any",
                            ctx=ast.Load(),
                        )
                        self.requires_any = True

            node.body = [ast.Pass()]
            signature = ast.unparse(node)

        finally:
            node.name = original_name
            node.body = original_body

            for argument, annotation in annotations:
                argument.annotation = annotation

        signature = signature.removesuffix("\n    pass")
        self._write(signature + " ...")

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        for decorator in node.decorator_list:
            self._write(f"@{ast.unparse(decorator)}")

        bases = [ast.unparse(base) for base in node.bases]

        if node.keywords:
            bases.extend(
                f"{keyword.arg}={ast.unparse(keyword.value)}"
                for keyword in node.keywords
            )

        suffix = f"({', '.join(bases)})" if bases else ""

        self._write(f"class {node.name}{suffix}:")
        self.indent += 1

        helpers = {
            statement.name
            for statement in node.body
            if isinstance(
                statement,
                (ast.FunctionDef, ast.AsyncFunctionDef),
            )
            and statement.name.startswith("__extended_lambda_")
        }

        initial_size = len(self.lines)

        for statement in node.body:
            if (
                isinstance(
                    statement,
                    (ast.FunctionDef, ast.AsyncFunctionDef),
                )
                and statement.name in helpers
            ):
                continue

            if isinstance(statement, ast.Assign):
                if (
                    isinstance(statement.value, ast.Name)
                    and statement.value.id in helpers
                ):
                    for target in statement.targets:
                        if isinstance(target, ast.Name):
                            self._write(f"{target.id}: Any")
                    continue

            if isinstance(statement, ast.AnnAssign):
                if (
                    isinstance(statement.value, ast.Name)
                    and statement.value.id in helpers
                ):
                    self.visit_AnnAssign(statement)
                    continue

            self.visit(statement)

        if len(self.lines) == initial_size:
            self._write("...")

        self.indent -= 1

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if isinstance(node.target, ast.Name):
            self._write(f"{node.target.id}: {ast.unparse(node.annotation)}")

    def visit_Pass(self, node: ast.Pass) -> None:
        self._write("...")

    def visit_TypeAlias(self, node: ast.TypeAlias) -> None:
        self._write(ast.unparse(node))
