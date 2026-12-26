"""Tokenize source while tracking absolute character offsets."""

from __future__ import annotations

import io
import tokenize
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LexToken:
    """A token with its kind, text and absolute start/end offsets."""

    type: int
    value: str
    start: int
    end: int


class Lexer:
    """Wrap :mod:`tokenize` and expose tokens with source offsets."""

    def __init__(self, source: str):
        self.source = source

        self._line_offsets = [0]

        for line in source.splitlines(keepends=True):
            self._line_offsets.append(self._line_offsets[-1] + len(line))

    def _offset(self, position: tuple[int, int]) -> int:
        line, column = position
        return self._line_offsets[line - 1] + column

    def tokenize(self) -> list[LexToken]:
        """Return tokens with absolute offsets; tokenizer errors become ``SyntaxError``."""
        try:
            tokens = tokenize.generate_tokens(io.StringIO(self.source).readline)

            return [
                LexToken(
                    token.type,
                    token.string,
                    self._offset(token.start),
                    self._offset(token.end),
                )
                for token in tokens
            ]

        except tokenize.TokenError as error:
            message, position = error.args
            line, column = position

            raise SyntaxError(f"{message} (línea {line}, columna {column})") from error


__all__ = ["LexToken", "Lexer"]
