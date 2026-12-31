from __future__ import annotations

import csv
import io
import json
import math
import os
import subprocess
import tempfile
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import TypeAlias

DEFAULT_DATA_DIR = Path.home() / ".local/state/gpu-usage"
FILENAME_FORMAT = "%Y-%m-%d-%H-%M-%S.%f"

GpuUsage: TypeAlias = dict[str, float | None]
GpuSamples: TypeAlias = list[GpuUsage | None] | None
UsageRow: TypeAlias = tuple[int, str, float | None]
ProcessRow: TypeAlias = tuple[str, str, float | None]


def parse_nonnegative(value: str | float) -> float | None:
    """ Return a finite nonnegative float, or None for unavailable input. """
    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) and number >= 0 else None


class NvidiaSmi:
    """ Keep process and usage memory in MiB. """

    def __init__(self, timeout: float = 30):
        self.timeout = timeout

    def _query(self, query: str) -> list[list[str]]:
        result = subprocess.run(
            ["nvidia-smi", f"--query-{query}", "--format=csv,noheader,nounits"],  # ruff: ignore[start-process-with-partial-path] -- Use PATH.
            capture_output=True, text=True, timeout=self.timeout, check=True,
        )
        rows = csv.reader(io.StringIO(result.stdout), skipinitialspace=True)
        return [[cell.strip() for cell in row] for row in rows]

    def metadata(self) -> dict[int, GpuMetadata]:
        """ Total memory is in GB. """
        metadata: dict[int, GpuMetadata] = {}
        for index_text, uuid, name, memory_total in self._query("gpu=index,uuid,name,memory.total"):
            index = int(index_text)
            memory = parse_nonnegative(memory_total)
            if index < 0 or memory is None: raise ValueError("GPU index or total memory unavailable")
            metadata[index] = GpuMetadata(uuid, name, round(memory / 1024, 3))
        return metadata

    def usage(self) -> list[UsageRow]:
        """ Return index, UUID and used MiB; unavailable memory remains None. """
        usage: list[UsageRow] = []
        for index_text, uuid, memory_used in self._query("gpu=index,uuid,memory.used"):
            index = int(index_text)
            if index < 0: raise ValueError("GPU indices must be nonnegative")
            usage.append((index, uuid, parse_nonnegative(memory_used)))
        return usage

    def processes(self) -> Iterator[ProcessRow]:
        """ Iterate UUID, PID text and used MiB; owner lookup interprets relevant PIDs. """
        return (
            (uuid, pid, parse_nonnegative(memory_used))
            for uuid, pid, memory_used in self._query("compute-apps=gpu_uuid,pid,used_gpu_memory")
        )


def sample_time(path: Path) -> datetime | None:
    """ Parse only canonical UTC sample filenames. """
    try:
        timestamp = datetime.strptime(path.stem, FILENAME_FORMAT).replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return timestamp if timestamp.strftime(FILENAME_FORMAT) == path.stem else None


def sample_paths(directory: Path) -> Iterator[Path]:
    """ Iterate canonical UTC sample files without reading their contents. """
    return (path for path in directory.glob("*.json") if path.is_file() and sample_time(path) is not None)


def save_json(directory: Path, filename: str, data: Mapping[str, object]) -> str:
    """ Atomically replace a JSON file without exposing partial content. """
    target = directory / filename
    fd, temporary_name = tempfile.mkstemp(dir=directory, prefix=".pending-")
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            json.dump(data, output, ensure_ascii=False, indent=2)
            output.write("\n")
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return target.name


@dataclass
class Sample:
    """ A UTC observation: flat per-index GPU dictionaries, with None for unknown data. """

    timestamp: datetime
    gpus: GpuSamples

    @classmethod
    def load(cls, path: Path) -> Sample:
        """ Read one canonical sample, preserving unknown values and explicit zeros. """
        timestamp = sample_time(path)
        if timestamp is None: raise ValueError(f"{path}: not a canonical UTC sample filename")
        return cls(timestamp, json.loads(path.read_text(encoding="utf-8"))["gpus"])

    def save(self, directory: Path) -> str:
        """ Publish this observation under its canonical UTC filename. """
        return save_json(directory, f"{self.timestamp.strftime(FILENAME_FORMAT)}.json", {"gpus": self.gpus})


def load_samples(directory: Path) -> list[Sample]:
    """ Load canonical observations from a server's sample directory in UTC order. """
    paths = sorted(sample_paths(directory / "sample"))
    if not paths: raise ValueError(f"{directory}: no canonical UTC sample files")
    return [Sample.load(path) for path in paths]


@dataclass
class GpuMetadata:
    """ Total memory is in GB (1024 MiB); metadata has no observation time. """

    uuid: str | None = None
    name: str | None = None
    memory_total: float | None = None


def load_metadata(directory: Path) -> dict[int, GpuMetadata]:
    """ Read optional metadata with integer GPU indices; never infer capacities. """
    path = directory / "metadata.json"
    metadata = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return {
        # Ignore extra input keys.
        int(index): GpuMetadata(**{key: value for key, value in details.items() if key in GpuMetadata.__dataclass_fields__})
        for index, details in metadata.items()
    }
