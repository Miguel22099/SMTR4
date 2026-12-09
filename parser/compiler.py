from __future__ import annotations

from types import CodeType

from .transformer import Transformer


class Compiler:
    def compile(
        self,
        source: str,
        filename: str = "<extended>",
    ) -> CodeType:
        transformer = Transformer()
        transformed = transformer.transform(source)
        return compile(
            transformed,
            filename,
            "exec",
        )
