"""Import hook that loads and caches ``.pykt`` modules."""

from __future__ import annotations

import hashlib
import importlib.abc
import importlib.machinery
import importlib.util
import json
import marshal
import struct
import sys
from collections.abc import Sequence
from pathlib import Path
from types import CodeType, ModuleType

from .compiler import Compiler
from .stub_generator import StubGenerator


class SMTR4Loader(importlib.abc.Loader):
    """Loader that compiles a ``.pykt`` source file with bytecode caching."""

    CACHE_VERSION = 1

    def __init__(self, path: Path) -> None:
        self.path = path

    def create_module(self, spec) -> ModuleType | None:
        return None

    def _generate_stub(self, source: str) -> None:
        stub_path = self.path.with_suffix(".pyi")

        try:
            if stub_path.exists():
                return

            stub = StubGenerator().generate(source)
            stub_path.write_text(stub, encoding="utf-8")

        except (OSError, SyntaxError):
            pass

    def _cache_path(self) -> Path:
        cache_tag = sys.implementation.cache_tag
        filename = f"{self.path.stem}.{cache_tag}.smtr4.pyc"

        return self.path.parent / "__pycache__" / filename

    def _source_hash(self, source: bytes) -> str:
        return hashlib.sha256(source).hexdigest()

    def _load_cache(
        self,
        cache_path: Path,
        source_hash: str,
    ) -> CodeType | None:
        try:
            data = cache_path.read_bytes()

            if data[:4] != importlib.util.MAGIC_NUMBER:
                return None

            header_size = struct.unpack(">I", data[4:8])[0]
            header_end = 8 + header_size

            header = json.loads(data[8:header_end])
            payload = data[header_end:]

            if header["cache_version"] != self.CACHE_VERSION:
                return None

            if header["source_hash"] != source_hash:
                return None

            code = marshal.loads(payload)

            if not isinstance(code, CodeType):
                return None

            return code

        except (OSError, ValueError, TypeError, KeyError, EOFError):
            return None

    def _save_cache(
        self,
        cache_path: Path,
        code: CodeType,
        source_hash: str,
    ) -> None:
        header = json.dumps(
            {
                "cache_version": self.CACHE_VERSION,
                "source_hash": source_hash,
            }
        ).encode("utf-8")

        data = (
            importlib.util.MAGIC_NUMBER
            + struct.pack(">I", len(header))
            + header
            + marshal.dumps(code)
        )

        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)

            temporary = cache_path.with_suffix(cache_path.suffix + ".tmp")

            temporary.write_bytes(data)
            temporary.replace(cache_path)

        except OSError:
            pass

    def exec_module(self, module: ModuleType) -> None:
        """Generate the stub if missing, compile (or reuse cached bytecode) and execute."""
        source = self.path.read_bytes()
        source_hash = self._source_hash(source)

        cache_path = self._cache_path()

        self._generate_stub(source.decode("utf-8"))

        code = self._load_cache(cache_path, source_hash)

        if code is None:
            compiler = Compiler()

            code = compiler.compile(
                source.decode("utf-8"),
                filename=str(self.path),
            )

            self._save_cache(cache_path, code, source_hash)

        module.__file__ = str(self.path)
        setattr(module, "__cached__", str(cache_path))

        exec(code, module.__dict__)


class SMTR4Finder(importlib.abc.MetaPathFinder):
    """Meta-path finder that resolves ``.pykt`` modules and packages."""

    def find_spec(
        self,
        fullname: str,
        path: Sequence[str] | None = None,
        target: ModuleType | None = None,
    ):
        module_name = fullname.rpartition(".")[2]

        search_paths = path if path is not None else sys.path

        for directory in search_paths:
            base = Path(directory)

            # Módulo individual.
            module_path = base / f"{module_name}.pykt"

            if module_path.is_file():
                loader = SMTR4Loader(module_path)

                return importlib.machinery.ModuleSpec(
                    fullname,
                    loader,
                    origin=str(module_path),
                )

            # Paquete SMTR4.
            package_path = base / module_name / "__init__.pykt"

            if package_path.is_file():
                loader = SMTR4Loader(package_path)

                spec = importlib.machinery.ModuleSpec(
                    fullname,
                    loader,
                    origin=str(package_path),
                    is_package=True,
                )

                spec.submodule_search_locations = [str(package_path.parent)]
                spec.has_location = True

                return spec

        return None


def install() -> None:
    """Register the SMTR4 finder once on ``sys.meta_path``."""

    if any(isinstance(finder, SMTR4Finder) for finder in sys.meta_path):
        return

    sys.meta_path.insert(0, SMTR4Finder())


__all__ = ["SMTR4Finder", "SMTR4Loader", "install"]
