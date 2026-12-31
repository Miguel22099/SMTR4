"""JSON-backed repositories and models."""

import json
import os
import warnings
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, IO, Self, dataclass_transform

from ..core.collections import MutableList
from ..core.generators import Counter
from ..definitions import SupportsJsonTransform

if TYPE_CHECKING:
    from _typeshed import SupportsRichComparison


def _atomic_write(path: str, write: Callable[[IO[str]], None]) -> None:
    """Write a whole file atomically: sibling temp file plus ``os.replace``.

    A crash mid-write only damages the temporary file, so the target can never
    be observed truncated.
    """

    target = Path(path)
    temporary = target.with_name(f"{target.name}.tmp")

    try:
        with open(temporary, "w", encoding="utf-8") as handle:
            write(handle)
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def _parse_line[T: SupportsJsonTransform](
    owner: type[T], line: str, number: int, path: str
) -> T | None:
    """Parse one JSON line, warning and returning ``None`` when it is corrupt."""

    try:
        return owner.from_json(json.loads(line))
    except (KeyError, ValueError, TypeError):
        warnings.warn(f"skipping corrupt JSON line {number} in {path}")
        return None


class Json_Repository[T: SupportsJsonTransform]:
    """JSON-lines persistence for model objects.

    Every record is stored as one JSON object per line (``.jsonl``); the
    repository serialises via ``item.to_json()`` and rebuilds via
    ``owner.from_json()``. ``load`` reads everything eagerly while
    ``lazy_load`` streams records one at a time.
    """

    def __init__(self, owner: type[T], file_path: str) -> None:
        if not file_path.endswith(".jsonl"):
            raise ValueError("file path of a Json_Repository must end with .jsonl")
        self._path = file_path
        self._owner = owner

    def save(self, data: Sequence[T]) -> None:
        def write(handle: IO[str]) -> None:
            for item in data:
                handle.write(json.dumps(item.to_json()) + "\n")

        _atomic_write(self._path, write)

    def add(self, item: T) -> None:
        with open(self._path, "a", encoding="utf-8") as f:
            f.write(json.dumps(item.to_json()) + "\n")

    def delete(self, item: T) -> bool:
        data = self.load()
        try:
            data.remove(item)
        except ValueError:
            return False
        self.save(data)
        return True

    def delete_where(self, condition: Callable[[T], bool]) -> int:
        """Remove every record matching ``condition`` and return how many were removed."""
        data = self.load()
        filtered = [item for item in data if not condition(item)]

        deleted = len(data) - len(filtered)

        if deleted:
            self.save(filtered)

        return deleted

    def load(self) -> list[T]:
        """Read all records; missing file returns ``[]`` and corrupt lines are warned and skipped."""
        records: list[T] = []

        try:
            with open(self._path, "r", encoding="utf-8") as f:
                for number, line in enumerate(f, start=1):
                    if not line.strip():
                        continue

                    item = _parse_line(self._owner, line, number, self._path)

                    if item is not None:
                        records.append(item)
        except FileNotFoundError:
            return []

        return records

    def lazy_load(self) -> Iterator[T]:
        """Like ``load`` but yields records as they are parsed."""
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                for number, line in enumerate(f, start=1):
                    if not line.strip():
                        continue

                    item = _parse_line(self._owner, line, number, self._path)

                    if item is not None:
                        yield item
        except FileNotFoundError:
            return

    def bind_repo(self, data: MutableList[T]) -> None:
        """Fill ``data`` from the file and persist it on every content change."""
        data.extend(self.load())
        data.contentChanged.connect(self.save)

    def lazy_bind_repo(self, data: MutableList[T], changes_before_write: int) -> None:
        """Fill ``data`` and batch saves every ``changes_before_write`` mutations."""
        counter: Counter | None = None

        def unbind(_: MutableList[T]) -> None:
            nonlocal counter

            counter = Counter(
                finish=changes_before_write,
            ).on_finish(lambda: self.save(data))

            data.contentChanged.disconnect(unbind)
            data.contentChanged.connect(bind)
            counter.count()

        def bind(_: MutableList[T]) -> None:
            if counter is not None:
                counter.count()

        data.extend(self.load())
        data.contentChanged.connect(unbind)


class Json_list[T: SupportsJsonTransform]:
    """Implements a list in persistent memory, sort, remove and pop materializes the full list in ram and rewrites the file"""

    def __str__(self) -> str:
        return f"[{', '.join(str(x) for x in self)}]"

    def __init__(self, owner: type[T], path: str) -> None:
        if not path.endswith(".jsonl"):
            raise ValueError("file path of a Json_list must end with .jsonl")
        self._owner = owner
        self._path = path
        Path(path).touch(exist_ok=True)

    def __iter__(self) -> Iterator[T]:
        with open(self._path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    yield self._owner.from_json(json.loads(line))

    def __len__(self) -> int:
        with open(self._path, "r", encoding="utf-8") as f:
            return sum(1 for line in f if line.strip())

    def __contains__(self, item: object) -> bool:
        return any(element == item for element in self)

    def append(self, item: T) -> None:
        with open(self._path, "a", encoding="utf-8") as f:
            f.write(json.dumps(item.to_json()) + "\n")

    def extend(self, data: Iterable[T]) -> None:
        with open(self._path, "a", encoding="utf-8") as f:
            for item in data:
                f.write(json.dumps(item.to_json()) + "\n")

    def clear(self) -> None:
        Path(self._path).write_text("", encoding="utf-8")

    def sort(
        self,
        *,
        key: Callable[[T], "SupportsRichComparison"],
        reverse: bool = False,
    ) -> None:
        data = sorted(self, key=key, reverse=reverse)
        self.clear()
        self.extend(data)

    def remove(self, item: T) -> None:
        data = list(self)
        data.remove(item)
        self.clear()
        self.extend(data)

    def pop(self, index: int = -1) -> T:
        data = list(self)
        item = data.pop(index)
        self.clear()
        self.extend(data)
        return item


class Single_Json_Saver[T]:
    """Persists a single value as one JSON document.

    Objects exposing `to_json()` are frozen recursively into plain data;
    `revive` rebuilds them on load.
    """

    def __init__(
        self, file_path: str, revive: Callable[[Any], T] | None = None
    ) -> None:
        self._path = file_path
        self._revive = revive

    @staticmethod
    def _freeze(value: Any) -> Any:
        if hasattr(value, "to_json"):
            return value.to_json()
        if isinstance(value, dict):
            return {
                key: Single_Json_Saver._freeze(item)
                for key, item in value.items()
            }
        if isinstance(value, (tuple, list)):
            return [Single_Json_Saver._freeze(item) for item in value]  # pyright: ignore[reportUnknownVariableType]
        return value

    def save(self, data: T | Sequence[T]) -> None:
        payload = self._freeze(data)

        _atomic_write(self._path, lambda handle: json.dump(payload, handle, indent=2))

    def save_tuple(self, *data: T) -> None:
        self.save(data)

    def _load_json(self) -> Any | None:
        """Read the stored document.

        A missing file yields ``None``. Corrupt JSON also yields ``None`` but
        emits a warning, so the two cases remain distinguishable by the caller.
        """

        try:
            with open(self._path, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return None
        except (json.JSONDecodeError, ValueError):
            warnings.warn(f"corrupt JSON document in {self._path}")
            return None

    def load(self) -> T | None:
        data = self._load_json()
        if data is None:
            return None
        return self._revive(data) if self._revive else data


@dataclass_transform()
@dataclass
class JsonModel:
    """Base class for dataclasses persisted as one JSON object per line.

    A subclass only needs to declare ``repo_name`` (the ``.jsonl`` file path);
    ``__init_subclass__`` turns the class into a dataclass and attaches the
    matching ``repository`` class attribute.
    """

    __abstract_model__: ClassVar[bool] = True

    repository: ClassVar[Json_Repository[Self]]
    repo_name: ClassVar[str]

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)

        if not cls.__dict__.get("__abstract_model__", False):
            if "repo_name" not in cls.__dict__:
                raise TypeError(f"{cls.__name__} must define 'repo_name'")
            cls.repository = Json_Repository(cls, cls.repo_name)

        dataclass(cls)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Self:
        """Rebuild the model, dropping keys that the schema no longer declares."""

        known = {field.name for field in fields(cls)}

        return cls(**{key: value for key, value in data.items() if key in known})


__all__ = ["Json_Repository", "Json_list", "JsonModel", "Single_Json_Saver"]
