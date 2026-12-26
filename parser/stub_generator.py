"""Generate ``.pyi`` stubs from extended Python source."""

from __future__ import annotations

import ast
import re

from .transformer import Transformer


class StubGenerator(ast.NodeVisitor):
    """Emit a type stub for transformed source, synthesizing required imports."""

    def __init__(self) -> None:
        self.lines: list[str] = []
        self.indent = 0
        self.requires_any = False
        self.requires_callable = False

    def _write(self, source: str) -> None:
        self.lines.append("    " * self.indent + source)

    def generate(self, source: str) -> str:
        """Transform ``source`` and return the corresponding ``.pyi`` stub text."""
        transformed = Transformer().transform(source)
        tree = ast.parse(transformed)

        self.lines.clear()
        self.indent = 0
        self.requires_any = False
        self.requires_callable = False

        self.visit(tree)

        self._insert_imports()

        return "\n".join(self.lines) + "\n"

    def _insert_imports(self) -> None:
        imports: list[str] = []

        if self.requires_callable and self._needs_import("Callable"):
            imports.append("from collections.abc import Callable")

        if self.requires_any and self._needs_import("Any"):
            imports.append("from typing import Any")

        if not imports:
            return

        index = 0

        while index < len(self.lines) and self.lines[index].lstrip().startswith(
            "from __future__"
        ):
            index += 1

        self.lines[index:index] = imports

    def _needs_import(self, name: str) -> bool:
        pattern = re.compile(rf"\b{re.escape(name)}\b")

        return not any(
            line.lstrip().startswith(("import ", "from ")) and pattern.search(line)
            for line in self.lines
        )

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

        initial_size = len(self.lines)

        for statement in node.body:
            if isinstance(
                statement,
                (ast.FunctionDef, ast.AsyncFunctionDef),
            ) and statement.name.startswith("__extended_lambda_"):
                continue

            self.visit(statement)

        if len(self.lines) == initial_size:
            self._write("...")

        self.indent -= 1

    def visit_Assign(self, node: ast.Assign) -> None:
        if not self._is_extended_lambda(node.value):
            return

        self.requires_callable = True
        self.requires_any = True

        for target in node.targets:
            if isinstance(target, ast.Name):
                self._write(f"{target.id}: Callable[..., Any]")

    @staticmethod
    def _is_extended_lambda(node: ast.expr) -> bool:
        return isinstance(node, ast.Name) and node.id.startswith("__extended_lambda_")

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if isinstance(node.target, ast.Name):
            self._write(f"{node.target.id}: {ast.unparse(node.annotation)}")

    def visit_Pass(self, node: ast.Pass) -> None:
        self._write("...")

    def visit_TypeAlias(self, node: ast.TypeAlias) -> None:
        self._write(ast.unparse(node))


__all__ = ["StubGenerator"]
