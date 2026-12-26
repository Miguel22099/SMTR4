"""Tests for ``SMTR4.data.json_repo``."""

from __future__ import annotations

import json
import warnings
from dataclasses import asdict, dataclass
from pathlib import Path

import pytest

from SMTR4.core.collections import MutableList
from SMTR4.data import (
    Json_list,
    Json_Repository,
    JsonModel,
    Single_Json_Saver,
)


@dataclass
class Item:
    id: int
    name: str

    def to_json(self) -> dict:
        return asdict(self)

    @classmethod
    def from_json(cls, data: dict) -> "Item":
        return cls(**data)


def _lines(path: Path) -> list[str]:
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class TestJsonModel:
    def test_subclass_requires_repo_name(self, tmp_path):
        with pytest.raises(TypeError, match="must define 'repo_name'"):

            class Broken(JsonModel):
                value: int

    def test_subclass_gets_repository_and_dataclass_behaviour(self, tmp_path):
        json_path = str(tmp_path / "models.jsonl")

        class Model(JsonModel):
            repo_name = json_path
            id: int
            name: str

        assert Model.repo_name == json_path
        assert isinstance(Model.repository, Json_Repository)

        item = Model(1, "a")
        assert item.to_json() == {"id": 1, "name": "a"}
        assert Model.from_json({"id": 1, "name": "a", "stale": True}) == item
        assert Model.from_json({"id": 2, "name": "b"}) != item

        Model.repository.save([item])
        assert Model.repository.load() == [item]

    def test_from_json_requires_known_fields(self, tmp_path):
        class Model(JsonModel):
            repo_name = str(tmp_path / "models.jsonl")
            id: int
            name: str

        with pytest.raises(TypeError):
            Model.from_json({"id": 1})


class TestJsonRepository:
    def test_rejects_non_jsonl_path(self, tmp_path):
        with pytest.raises(ValueError, match=r"\.jsonl"):
            Json_Repository(Item, str(tmp_path / "items.json"))

    def test_missing_file_lists_empty(self, tmp_path):
        repo = Json_Repository(Item, str(tmp_path / "missing.jsonl"))

        assert repo.load() == []
        assert list(repo.lazy_load()) == []

    def test_save_load_add(self, tmp_path):
        path = tmp_path / "items.jsonl"
        repo = Json_Repository(Item, str(path))

        repo.save([Item(1, "a"), Item(2, "b")])
        assert repo.load() == [Item(1, "a"), Item(2, "b")]
        assert list(repo.lazy_load()) == [Item(1, "a"), Item(2, "b")]

        repo.add(Item(3, "c"))
        assert repo.load() == [Item(1, "a"), Item(2, "b"), Item(3, "c")]
        assert not (tmp_path / "items.jsonl.tmp").exists()

    def test_save_is_atomic_and_replaces_content(self, tmp_path):
        path = tmp_path / "items.jsonl"
        repo = Json_Repository(Item, str(path))

        repo.save([Item(1, "a"), Item(2, "b")])
        repo.save([Item(3, "c")])

        assert repo.load() == [Item(3, "c")]
        assert len(_lines(path)) == 1
        assert list(tmp_path.iterdir()) == [path]

    def test_load_ignores_blank_lines(self, tmp_path):
        path = tmp_path / "items.jsonl"
        path.write_text(
            '\n{"id": 1, "name": "a"}\n\n{"id": 2, "name": "b"}\n',
            encoding="utf-8",
        )
        repo = Json_Repository(Item, str(path))

        assert repo.load() == [Item(1, "a"), Item(2, "b")]

    def test_load_warns_and_skips_corrupt_lines(self, tmp_path):
        path = tmp_path / "items.jsonl"
        path.write_text(
            '{"id": 1, "name": "a"}\nnot json\n{"id": 2}\n{"id": 3, "name": "c"}\n',
            encoding="utf-8",
        )
        repo = Json_Repository(Item, str(path))

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            loaded = repo.load()

        assert loaded == [Item(1, "a"), Item(3, "c")]
        messages = [str(record.message) for record in caught]
        assert any("skipping corrupt JSON line 2" in message for message in messages)
        assert any("skipping corrupt JSON line 3" in message for message in messages)

    def test_delete(self, tmp_path):
        path = tmp_path / "items.jsonl"
        repo = Json_Repository(Item, str(path))
        repo.save([Item(1, "a"), Item(2, "b")])

        assert repo.delete(Item(1, "a")) is True
        assert repo.load() == [Item(2, "b")]
        assert repo.delete(Item(9, "missing")) is False

    def test_delete_where(self, tmp_path):
        path = tmp_path / "items.jsonl"
        repo = Json_Repository(Item, str(path))
        repo.save([Item(1, "a"), Item(2, "b"), Item(3, "a")])

        assert repo.delete_where(lambda item: item.name == "a") == 2
        assert repo.load() == [Item(2, "b")]

        assert repo.delete_where(lambda item: item.name == "zzz") == 0

    def test_bind_repo_loads_and_persists_changes(self, tmp_path):
        path = tmp_path / "items.jsonl"
        repo = Json_Repository(Item, str(path))
        repo.save([Item(1, "a")])
        data: MutableList[Item] = MutableList()

        repo.bind_repo(data)
        assert list(data) == [Item(1, "a")]

        data.append(Item(2, "b"))
        assert repo.load() == [Item(1, "a"), Item(2, "b")]

    def test_lazy_bind_repo_batches_writes(self, tmp_path):
        path = tmp_path / "items.jsonl"
        repo = Json_Repository(Item, str(path))
        repo.save([Item(1, "a")])
        data: MutableList[Item] = MutableList()
        repo.lazy_bind_repo(data, changes_before_write=2)

        assert list(data) == [Item(1, "a")]

        data.append(Item(2, "b"))
        assert len(_lines(path)) == 1  # still pending the second change

        data.append(Item(3, "c"))
        assert len(_lines(path)) == 3
        assert repo.load() == [Item(1, "a"), Item(2, "b"), Item(3, "c")]

        # After saving, the counter resets and batches the next two changes again.
        data.append(Item(4, "d"))
        assert len(_lines(path)) == 3
        data.append(Item(5, "e"))
        assert len(_lines(path)) == 5

    def test_lazy_bind_repo_with_single_change_budget_saves_first_change(self, tmp_path):
        path = tmp_path / "items.jsonl"
        repo = Json_Repository(Item, str(path))
        data: MutableList[Item] = MutableList()
        repo.lazy_bind_repo(data, changes_before_write=1)

        data.append(Item(1, "a"))

        assert repo.load() == [Item(1, "a")]


class TestJsonList:
    def test_rejects_non_jsonl_path(self, tmp_path):
        with pytest.raises(ValueError, match=r"\.jsonl"):
            Json_list(Item, str(tmp_path / "items.json"))

    def test_append_iter_len_contains(self, tmp_path):
        path = tmp_path / "list.jsonl"
        items = Json_list(Item, str(path))

        assert path.exists()
        assert len(items) == 0
        assert list(items) == []
        assert Item(1, "a") not in items

        items.append(Item(1, "a"))
        items.extend([Item(2, "b"), Item(3, "c")])

        assert len(items) == 3
        assert list(items) == [Item(1, "a"), Item(2, "b"), Item(3, "c")]
        assert Item(2, "b") in items
        assert str(items).startswith("[") and str(items).endswith("]")

    def test_clear(self, tmp_path):
        items = Json_list(Item, str(tmp_path / "list.jsonl"))
        items.append(Item(1, "a"))

        items.clear()

        assert len(items) == 0
        assert list(items) == []

    def test_sort_replace_and_reverse(self, tmp_path):
        items = Json_list(Item, str(tmp_path / "list.jsonl"))
        items.extend([Item(2, "b"), Item(1, "a"), Item(3, "c")])

        items.sort(key=lambda item: item.name)
        assert list(items) == [Item(1, "a"), Item(2, "b"), Item(3, "c")]

        items.sort(key=lambda item: item.id, reverse=True)
        assert list(items) == [Item(3, "c"), Item(2, "b"), Item(1, "a")]

    def test_remove_and_pop(self, tmp_path):
        items = Json_list(Item, str(tmp_path / "list.jsonl"))
        items.extend([Item(1, "a"), Item(2, "b"), Item(3, "c")])

        items.remove(Item(2, "b"))
        assert list(items) == [Item(1, "a"), Item(3, "c")]
        with pytest.raises(ValueError):
            items.remove(Item(9, "missing"))

        assert items.pop() == Item(3, "c")
        assert items.pop(0) == Item(1, "a")
        assert list(items) == []


@dataclass
class Box:
    label: str

    def to_json(self) -> dict:
        return asdict(self)


class TestSingleJsonSaver:
    def test_save_and_load_without_revive(self, tmp_path):
        path = tmp_path / "single.json"
        saver = Single_Json_Saver(str(path))

        saver.save({"a": 1, "items": [Box("x")]})

        assert json.loads(path.read_text(encoding="utf-8")) == {
            "a": 1,
            "items": [{"label": "x"}],
        }
        assert saver.load() == {"a": 1, "items": [{"label": "x"}]}
        assert not (tmp_path / "single.json.tmp").exists()

    def test_save_tuple_and_revive(self, tmp_path):
        path = tmp_path / "single.json"
        saver = Single_Json_Saver(
            str(path), revive=lambda data: [Box(item["label"]) for item in data]
        )

        saver.save_tuple(Box("a"), Box("b"))

        assert saver.load() == [Box("a"), Box("b")]

    def test_missing_file_returns_none(self, tmp_path):
        saver = Single_Json_Saver(str(tmp_path / "missing.json"))

        assert saver.load() is None

    def test_corrupt_json_warns_and_returns_none(self, tmp_path):
        path = tmp_path / "broken.json"
        path.write_text("{not valid", encoding="utf-8")
        saver = Single_Json_Saver(str(path))

        with pytest.warns(UserWarning, match="corrupt JSON document"):
            assert saver.load() is None
