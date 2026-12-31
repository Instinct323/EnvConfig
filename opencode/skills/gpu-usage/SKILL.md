---
name: gpu-usage
description: Use for Linux NVIDIA GPU monitoring and per-user usage-pattern analysis.
---

# GPU Usage

Run `scripts/gpu_usage.py` on each Linux NVIDIA server; use `--help` for options. `--frequency` is samples per day; `0` samples once. Data defaults to `~/.local/state/gpu-usage/`; never replace `sample/.lock`.

For visualization, install `numpy` and `matplotlib` on each server and run locally:

```bash
python scripts/visualize.py
```

Download each server's `visualize.jpg` after rendering.

`metadata.json` maps GPU indices to `uuid`, `name`, and `memory_total`. In UTC-named samples, `gpus` positions are GPU indices; each card maps `__all__` to total used memory and usernames to per-user memory. Values are GB (1024 MiB); only per-card user sums strictly above `--min-memory` are recorded. `<unknown>` is an unresolved username; `null` is unavailable data.

The chart shows GPU memory / GPU capacity and reported user memory / total server GPU capacity. Missing users do not imply zero usage. Blocks extend to the next sample as a display assumption, not a measurement; metadata does not verify historical GPU-index mappings. Memory occupancy is not compute utilization.
