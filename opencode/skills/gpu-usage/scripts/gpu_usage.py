from __future__ import annotations

import argparse
import csv
import fcntl
import os
import subprocess
import sys
import time
from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from threading import TIMEOUT_MAX
from types import TracebackType

import utils

NVIDIA_SMI = utils.NvidiaSmi()


def nonnegative(value: str) -> float:
    number = utils.parse_nonnegative(value)
    if number is None: raise argparse.ArgumentTypeError("must be a finite nonnegative number")
    return number


def sampling_period(value: str) -> timedelta:
    """ Parse samples per day as a representable, waitable period; zero means one shot. """
    number = nonnegative(value)
    if number == 0:
        # Nonzero decimal input may underflow to float zero; it must not trigger one-shot mode.
        try:
            if not Decimal(value).is_zero(): raise argparse.ArgumentTypeError("frequency is too small for the timeout range")
        except InvalidOperation as error:
            raise argparse.ArgumentTypeError("frequency is outside the supported range") from error
        return timedelta(0)
    seconds = 86400 / number
    if not 0 < seconds <= TIMEOUT_MAX:
        raise argparse.ArgumentTypeError("frequency yields a period outside the platform timeout range")
    period = timedelta(seconds=seconds)
    if not 0 < period.total_seconds() <= TIMEOUT_MAX:
        raise argparse.ArgumentTypeError("frequency yields a period below timedelta resolution or outside the timeout range")
    return period


def select_users(
    gpu_by_uuid: Mapping[str, utils.GpuUsage],
    processes: Iterable[utils.ProcessRow],
    errors: list[str],
    min_memory_mib: float,
) -> dict[str, dict[str, float]]:
    """ Apply the threshold to per-GPU user totals, converting MiB to GB. """
    users_by_uuid: dict[str, dict[str, float]] = {uuid: {} for uuid in gpu_by_uuid}
    unknown_memory = False
    unmapped_gpu = False
    for uuid, pid, memory in processes:
        known_gpu = uuid in users_by_uuid
        if not known_gpu: unmapped_gpu = True
        if memory is None:
            unknown_memory = True
            continue
        if not known_gpu: continue

        # nvidia-smi has no usernames; resolve each local process owner.
        username = "<unknown>"
        try:
            username = Path(f"/proc/{int(pid)}").owner()
        except (OSError, KeyError) as error:
            errors.append(f"compute-apps: username lookup failed ({type(error).__name__})")
        users = users_by_uuid[uuid]
        users[username] = users.get(username, 0) + memory

    if unknown_memory: errors.append("compute-apps: skipped processes with unavailable memory")
    if unmapped_gpu: errors.append("compute-apps: skipped processes without a matching GPU")
    return {
        uuid: {
            username: round(memory / 1024, 3)
            for username, memory in users.items() if memory > min_memory_mib
        }
        for uuid, users in users_by_uuid.items()
    }


def collect(min_memory_mib: float) -> tuple[utils.GpuSamples, list[str]]:
    """ Keep failed queries distinct from empty results. """
    errors: list[str] = []
    try:
        usage = NVIDIA_SMI.usage()
        # Array positions are GPU indices; preserve gaps as None.
        gpus: list[utils.GpuUsage | None] = [None] * (max((index for index, _, _ in usage), default=-1) + 1)
        gpu_by_uuid: dict[str, utils.GpuUsage] = {}
        for index, uuid, memory in usage:
            if memory is None: errors.append("gpu: memory unavailable")
            gpu: utils.GpuUsage = {"__all__": None if memory is None else round(memory / 1024, 3)}
            gpus[index] = gpu
            gpu_by_uuid[uuid] = gpu
    except (OSError, subprocess.SubprocessError, ValueError, csv.Error) as error:
        # Omit raw driver errors that could contain UUIDs or names.
        return None, [f"gpu: {type(error).__name__}"]

    try:
        processes = NVIDIA_SMI.processes()
        users_by_uuid = select_users(gpu_by_uuid, processes, errors, min_memory_mib)
        # Commit only after the whole batch parses.
        for uuid, users in users_by_uuid.items(): gpu_by_uuid[uuid].update(users)
    except (OSError, subprocess.SubprocessError, ValueError, csv.Error) as error:
        errors.append(f"compute-apps: {type(error).__name__}")
        # A total-only dictionary means a successful query with no qualifying users.
        gpus = [None] * len(gpus)
    return gpus, list(dict.fromkeys(errors))


class SampleStore:
    """ Hold the sample-directory lock for the context's lifetime. """

    def __init__(self, directory: Path, retention: int, resume: bool = True):
        self.directory = directory.expanduser()
        self.sample_directory = self.directory / "sample"
        self.retention = retention
        self.resume = resume
        self.last_sample: datetime | None = None

    def __enter__(self) -> SampleStore:  # ruff: ignore[non-self-return-type] -- Keep Python 3.10 without typing_extensions.
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.directory.chmod(0o700)
        self.sample_directory.mkdir(exist_ok=True, mode=0o700)
        self.sample_directory.chmod(0o700)
        # Never replace the lock file: other processes could lock a different inode.
        self._lock_fd = os.open(self.sample_directory / ".lock", os.O_CREAT | os.O_RDWR, 0o600)
        try:
            os.fchmod(self._lock_fd, 0o600)
            fcntl.flock(self._lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.last_sample = self.latest_sample_time() if self.resume else None
        except BaseException:
            os.close(self._lock_fd)
            raise
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc_value: BaseException | None, traceback: TracebackType | None,
    ):
        os.close(self._lock_fd)

    def latest_sample_time(self) -> datetime | None:
        """ Inspect canonical filenames once at startup, without reading JSON content. """
        latest = max(utils.sample_paths(self.sample_directory), default=None)
        return utils.sample_time(latest) if latest is not None else None

    def save_sample(self, now: datetime, gpus: utils.GpuSamples) -> str:
        """ Publish atomically; retention uses sample start times. """
        filename = utils.Sample(now, gpus).save(self.sample_directory)
        self.last_sample = now

        cutoff = now - timedelta(days=self.retention)
        cutoff_name = cutoff.strftime(utils.FILENAME_FORMAT) + ".json"
        for path in self.sample_directory.glob("*.json"):
            # Canonical UTC filenames sort chronologically; validate only deletion candidates.
            if path.name >= cutoff_name: continue
            sampled_at = utils.sample_time(path)
            if sampled_at is not None and sampled_at < cutoff: path.unlink()
        return filename

    def save_metadata(self, metadata: Mapping[int, utils.GpuMetadata]) -> str:
        """ Publish metadata through the same locked store as samples. """
        data = {str(index): vars(details) for index, details in metadata.items()}
        return utils.save_json(self.directory, "metadata.json", data)


def run(args: argparse.Namespace):
    """ Sample on start-time deadlines while the store owns the lock. """
    with SampleStore(args.data_dir, args.retention, resume=bool(args.period)) as store:
        try:
            metadata = NVIDIA_SMI.metadata()
        except (OSError, subprocess.SubprocessError, ValueError, csv.Error) as error:
            print(f"metadata: {type(error).__name__}", file=sys.stderr, flush=True)
        else:
            store.save_metadata(metadata)

        min_memory_mib = args.min_memory * 1024
        while True:
            now = datetime.now(timezone.utc)
            if store.last_sample is not None:
                remaining = (args.period - (now - store.last_sample)).total_seconds()
                if remaining > 0:
                    time.sleep(min(remaining, TIMEOUT_MAX))
                    continue
            gpus, errors = collect(min_memory_mib)
            filename = store.save_sample(now, gpus)
            if errors:
                status = "error" if gpus is None else "partial"
                message = "; ".join(errors)
                print(f"{filename}: {status}: {message}", file=sys.stderr, flush=True)
            print(filename, flush=True)
            if not args.period: break


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sample local NVIDIA GPUs and process users into UTC-named JSON files")
    parser.add_argument("--data-dir", type=Path, default=utils.DEFAULT_DATA_DIR)
    parser.add_argument("--frequency", dest="period", metavar="SAMPLES_PER_DAY", type=sampling_period, default="100",
                        help="samples per day (fractions allowed); 0 samples once, default: 100")
    parser.add_argument("--retention", type=int, default=10)
    parser.add_argument("--min-memory", type=nonnegative, default=1,
                        help="per-user memory threshold per GPU in GB (1 GB = 1024 MiB); strictly greater, default: 1")
    args = parser.parse_args()
    if args.retention <= 0: parser.error("--retention must be a positive integer")
    os.umask(0o077)
    try:
        run(args)
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError) as error:
        print(f"gpu-usage: {error}", file=sys.stderr)
        sys.exit(2)
