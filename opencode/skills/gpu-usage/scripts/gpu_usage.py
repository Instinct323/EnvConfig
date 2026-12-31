import argparse
import csv
import fcntl
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

FILENAME_FORMAT = "%Y-%m-%d-%H-%M-%S.%fZ"


def parse_nonnegative(value):
    """ Return a finite nonnegative float, or None for unavailable input. """
    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) and number >= 0 else None


def nonnegative(value):
    number = float(value)  # Preserve argparse's error for malformed numeric syntax.
    if parse_nonnegative(number) is None: raise argparse.ArgumentTypeError("must be a finite nonnegative number")
    return number


def query_rows(query):
    """ Query fixed fields with CSV parsing for quoted and empty values. """
    result = subprocess.run(
        ["nvidia-smi", f"--query-{query}", "--format=csv,noheader,nounits"],  # ruff: ignore[start-process-with-partial-path] -- Use PATH.
        capture_output=True, text=True, timeout=30, check=True,
    )
    rows = csv.reader(io.StringIO(result.stdout), skipinitialspace=True)
    return [[cell.strip() for cell in row] for row in rows]


def select_users(gpu_by_uuid, processes, errors, min_memory_mib):
    """ Sum qualifying process MiB by GPU and username, then return rounded GB totals. """
    users_by_uuid = {uuid: {} for uuid in gpu_by_uuid}
    unknown_memory = False
    unmapped_gpu = False
    for uuid, pid, memory_used in processes:
        known_gpu = uuid in users_by_uuid
        if not known_gpu: unmapped_gpu = True
        memory = parse_nonnegative(memory_used)
        if memory is None:
            unknown_memory = True
            continue
        if memory <= min_memory_mib or not known_gpu: continue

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
        uuid: {username: round(memory / 1024, 3) for username, memory in users.items()}
        for uuid, users in users_by_uuid.items()
    }


def collect(min_memory_mib):
    """ Return GPU data and diagnostics; failed queries remain distinct from empty results. """
    errors = []
    try:
        rows = query_rows("gpu=index,uuid,utilization.gpu,memory.used")
        indices = [int(index) for index, _, _, _ in rows]
        if any(index < 0 for index in indices): raise ValueError("GPU indices must be nonnegative")
        # Array positions are GPU indices; preserve gaps as None.
        gpus = [None] * (max(indices, default=-1) + 1)
        gpu_by_uuid = {}
        for index, (_, uuid, utilization, memory_used) in zip(indices, rows):
            utilization = parse_nonnegative(utilization)
            memory = parse_nonnegative(memory_used)
            if utilization is None: errors.append("gpu: utilization unavailable")
            if memory is None: errors.append("gpu: memory unavailable")
            gpu = {
                "utilization": None if utilization is None else round(utilization, 3),
                "memory_used": None if memory is None else round(memory / 1024, 3), "users": None,
            }
            gpus[index] = gpu
            gpu_by_uuid[uuid] = gpu
    except (OSError, subprocess.SubprocessError, ValueError, csv.Error) as error:
        # Omit raw driver errors that could contain UUIDs or names.
        return None, [f"gpu: {type(error).__name__}"]

    try:
        processes = query_rows("compute-apps=gpu_uuid,pid,used_gpu_memory")
        users_by_uuid = select_users(gpu_by_uuid, processes, errors, min_memory_mib)
        # Commit only after the whole batch parses; errors leave users=None.
        for uuid, users in users_by_uuid.items(): gpu_by_uuid[uuid]["users"] = users
    except (OSError, subprocess.SubprocessError, ValueError, csv.Error) as error:
        errors.append(f"compute-apps: {type(error).__name__}")
    return gpus, list(dict.fromkeys(errors))


def save_sample(directory, retention, now, gpus):
    """ Publish one sample atomically and expire files by their UTC filenames. """
    target = directory / f"{now.strftime(FILENAME_FORMAT)}.json"
    fd, temporary = tempfile.mkstemp(dir=directory, prefix=".pending-")
    temporary = Path(temporary)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            json.dump({"gpus": gpus}, output, ensure_ascii=False, indent=2)
            output.write("\n")
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)

    cutoff = now - timedelta(days=retention)
    for path in directory.glob("*.json"):
        try:
            sampled_at = datetime.strptime(path.stem, FILENAME_FORMAT).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        if sampled_at.strftime(FILENAME_FORMAT) != path.stem: continue
        if sampled_at < cutoff: path.unlink()
    return target.name


def run(args):
    """ Hold an exclusive lock throughout sampling; process exit releases it. """
    directory = args.data_dir.expanduser()
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    directory.chmod(0o700)
    # Never replace the lock file: other processes could lock a different inode.
    fd = os.open(directory / ".sample.lock", os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(fd, "w") as lock:
        os.fchmod(lock.fileno(), 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        min_memory_mib = args.min_memory * 1024
        while True:
            now = datetime.now(timezone.utc)
            gpus, errors = collect(min_memory_mib)
            filename = save_sample(directory, args.retention, now, gpus)
            if errors:
                status = "error" if gpus is None else "partial"
                message = "; ".join(errors)
                print(f"{filename}: {status}: {message}", file=sys.stderr, flush=True)
            print(filename, flush=True)
            if args.interval == 0: break
            # Wait after collection, so sample spacing includes query time.
            time.sleep(args.interval * 86400)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sample local NVIDIA GPUs and process users into UTC-named JSON files")
    parser.add_argument("--data-dir", type=Path, default=Path.home() / ".local/state/gpu-usage")
    parser.add_argument("--interval", type=nonnegative, default=0.002)
    parser.add_argument("--retention", type=int, default=10)
    parser.add_argument("--min-memory", type=nonnegative, default=1,
                        help="per-process memory threshold in GB (1 GB = 1024 MiB); strictly greater, default: 1")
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
