"""SQL-backed repository implementations."""

import sqlite3
import threading
from dataclasses import fields, is_dataclass
from types import UnionType
from typing import Any, Union, get_args, get_origin, get_type_hints

from ..definitions import HasId


class SQLite_Repository[T: HasId]:
    """SQLite persistence for dataclasses that expose an integer ``id``.

    The table is created (if missing) from the dataclass fields; ``id`` becomes
    the primary key and ``save`` upserts every row in a single transaction.
    Each thread gets its own connection, so instances are safe to use from
    worker threads.
    """

    def __init__(self, owner: type[T], database: str, table: str):
        if not is_dataclass(owner):
            raise ValueError("owner must be a dataclass")
        self._owner = owner
        self._database = database
        self._table = table
        self._local = threading.local()

        try:
            self._hints = get_type_hints(owner)
        except NameError:
            self._hints = {field.name: field.type for field in fields(owner)}

        self._create_table()

    def _connect(self) -> sqlite3.Connection:
        """Return this thread's connection, creating it on first use."""

        connection: sqlite3.Connection | None = getattr(
            self._local, "connection", None
        )

        if connection is None:
            connection = sqlite3.connect(self._database)
            self._local.connection = connection

        return connection

    @staticmethod
    def _quote(identifier: str) -> str:
        """Quote a SQL identifier, doubling any embedded double quote."""

        return '"' + identifier.replace('"', '""') + '"'

    def _annotation(self, name: str, fallback: Any) -> Any:
        return self._hints.get(name, fallback)

    def _create_table(self) -> None:
        columns = []

        for field in fields(self._owner):
            sql_type = self._get_sql_type(self._annotation(field.name, field.type))

            if field.name == "id":
                sql_type += " PRIMARY KEY"

            columns.append(f"{self._quote(field.name)} {sql_type}")

        query = f"""
            CREATE TABLE IF NOT EXISTS {self._quote(self._table)} (
                {", ".join(columns)}
            )
        """

        connection = self._connect()
        connection.execute(query)
        connection.commit()

    @staticmethod
    def _get_sql_type(annotation: Any) -> str:
        types = {
            int: "INTEGER",
            str: "TEXT",
            float: "REAL",
            bytes: "BLOB",
            bool: "INTEGER",
        }

        origin = get_origin(annotation)

        if origin in (Union, UnionType):
            annotation = next(
                arg for arg in get_args(annotation) if arg is not type(None)
            )

        return types.get(annotation, "TEXT")

    def save(self, data: list[T]) -> None:
        names = [field.name for field in fields(self._owner)]
        quoted = ", ".join(self._quote(name) for name in names)
        placeholders = ", ".join("?" for _ in names)

        insert = (
            f"INSERT INTO {self._quote(self._table)} ({quoted}) "
            f"VALUES ({placeholders})"
        )
        upsert = (
            f"INSERT OR REPLACE INTO {self._quote(self._table)} ({quoted}) "
            f"VALUES ({placeholders})"
        )

        id_index = names.index("id")
        values = [tuple(getattr(item, name) for name in names) for item in data]

        new_rows = [row for row in values if row[id_index] is None]
        existing_rows = [row for row in values if row[id_index] is not None]

        connection = self._connect()

        with connection:
            if new_rows:
                connection.executemany(insert, new_rows)

            if existing_rows:
                connection.executemany(upsert, existing_rows)

    def load(self) -> list[T]:
        names = [field.name for field in fields(self._owner)]
        columns = ", ".join(self._quote(name) for name in names)

        cursor = self._connect().execute(
            f"SELECT {columns} FROM {self._quote(self._table)}"
        )

        return [self._owner(*self._coerce(row)) for row in cursor.fetchall()]

    def _coerce(self, row: tuple[Any, ...]) -> list[Any]:
        """Rebuild Python types SQLite cannot store natively (``bool``)."""

        values: list[Any] = []

        for field, value in zip(fields(self._owner), row, strict=False):
            annotation = self._annotation(field.name, field.type)

            if annotation is bool and value is not None:
                value = bool(value)

            values.append(value)

        return values

    def close(self) -> None:
        """Close this thread's connection, if one was opened."""

        connection: sqlite3.Connection | None = getattr(
            self._local, "connection", None
        )

        if connection is not None:
            connection.close()
            del self._local.connection

    def __enter__(self) -> "SQLite_Repository[T]":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()


__all__ = ["SQLite_Repository"]
