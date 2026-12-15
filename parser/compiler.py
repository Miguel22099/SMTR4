"""Source compiler that applies the extended-lambda transformer."""

from __future__ import annotations

from types import CodeType

from .transformer import Transformer


class Compiler:
    """Compile extended Python source into a code object."""

    def compile(
        self,
        source: str,
        filename: str = "<extended>",
    ) -> CodeType:
        """Transform ``source`` and compile it as an executable module."""
        transformer = Transformer()
        transformed = transformer.transform(source)
        return compile(
            transformed,
            filename,
            "exec",
        )


__all__ = ["Compiler"]
