"""Tests for ``SMTR4.data.sqlite_repo``."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from SMTR4.data import SQLite_Repository


@dataclass
class Record:
    id: int | None
    name: str
    active: bool
    score: float = 0.0


class TestSQLiteRepository:
    def test_owner_must_be_dataclass(self, tmp_path):
        class Plain:
            id = 1

        with pytest.raises(ValueError, match="must be a dataclass"):
            SQLite_Repository(Plain, str(tmp_path / "db.sqlite"), "plain")

    def test_save_and_load_roundtrip(self, tmp_path):
        repo = SQLite_Repository(Record, str(tmp_path / "db.sqlite"), "records")

        repo.save([Record(None, "a", True, 1.5)])
        loaded = repo.load()

        assert len(loaded) == 1
        row = loaded[0]
        assert row.id == 1
        assert row.name == "a"
        assert row.active is True
        assert row.score == 1.5
        assert isinstance(row.active, bool)

        repo.close()

    def test_save_upserts_existing_ids(self, tmp_path):
        repo = SQLite_Repository(Record, str(tmp_path / "db.sqlite"), "records")
        repo.save([Record(7, "a", True)])
        repo.save([Record(7, "updated", False)])

        assert repo.load() == [Record(7, "updated", False)]
        repo.close()

    def test_save_mixes_new_and_existing_rows(self, tmp_path):
        repo = SQLite_Repository(Record, str(tmp_path / "db.sqlite"), "records")
        repo.save([Record(1, "a", True)])
        repo.save([Record(None, "b", False), Record(1, "a2", False)])

        loaded = {item.name: item for item in repo.load()}
        assert set(loaded) == {"a2", "b"}
        assert loaded["a2"] == Record(1, "a2", False)
        assert loaded["b"].active is False
        repo.close()

    def test_context_manager_closes_connection(self, tmp_path):
        with SQLite_Repository(Record, str(tmp_path / "db.sqlite"), "records") as repo:
            repo.save([Record(1, "a", True)])
            assert repo.load() == [Record(1, "a", True)]

        assert getattr(repo._local, "connection", None) is None
        repo.close()  # idempotent

    def test_quotes_identifiers(self, tmp_path):
        assert SQLite_Repository._quote('a"b') == '"a""b"'

        repo = SQLite_Repository(Record, str(tmp_path / "db.sqlite"), 'odd "table" name')
        repo.save([Record(1, "a", True)])

        assert repo.load() == [Record(1, "a", True)]
        repo.close()

    def test_sql_type_mapping(self):
        assert SQLite_Repository._get_sql_type(int) == "INTEGER"
        assert SQLite_Repository._get_sql_type(str) == "TEXT"
        assert SQLite_Repository._get_sql_type(float) == "REAL"
        assert SQLite_Repository._get_sql_type(bytes) == "BLOB"
        assert SQLite_Repository._get_sql_type(bool) == "INTEGER"
        assert SQLite_Repository._get_sql_type(int | None) == "INTEGER"
        assert SQLite_Repository._get_sql_type(list[str]) == "TEXT"

    def test_connection_is_reused_within_thread(self, tmp_path):
        repo = SQLite_Repository(Record, str(tmp_path / "db.sqlite"), "records")

        first = repo._connect()
        second = repo._connect()

        assert first is second
        repo.close()
