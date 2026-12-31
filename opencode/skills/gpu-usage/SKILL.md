---
name: gpu-usage
description: Use for Linux NVIDIA GPU monitoring and per-user usage-pattern analysis.
---

# GPU Usage

Run `scripts/gpu_usage.py` locally; requires `nvidia-smi` on PATH.

- `--data-dir`: `~/.local/state/gpu-usage/`; `--interval`: days, default `0.002`, `0` samples once; `--retention`: days, default `10`.
- `--min-memory`: finite nonnegative GB, default `1`; **1 GB = 1024 MiB**, strict `>` per process per GPU before aggregation or rounding.
- JSON: `gpus` positions are GPU indices (`null` gaps); cards contain `utilization` (%), `memory_used` (GB), and `users: {username: memory_used_GB}`. Per card/user, sum qualifying raw MiB then `round(total_MiB / 1024, 3)`; other metrics use `round(value, 3)`. No other fields are stored.
- One UTC-named JSON/sample; retrieve servers into separate directories. Same-directory instances share a lifetime lock; never replace `.sample.lock`. **Incompatible format:** users were a process list; older metrics used strings/MiB. Old files are not migrated; normalize before combining.
- GPU/process failures yield `gpus: null` / `users: null`; unavailable metrics are `null`, diagnostics go to stderr. Successful empty users are `{}`. Lookup failures use reserved key `<unknown>`; a real namesake would share the bucket. Empty users do not imply idle: low-memory, unknown-memory, or unmapped processes may be absent.
- Analyze by server/card/user and filename UTC time; interval/threshold come from deployment configuration. Estimate GPU-hours as distinct cards/user/snapshot * interval (days) * 24, not runtime or per-user utilization. Do not extrapolate single shots or gaps; short jobs, permissions, containers, and changing card indices limit coverage.
