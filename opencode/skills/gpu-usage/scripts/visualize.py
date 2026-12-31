from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TypeAlias

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import utils
from matplotlib.colors import Normalize
from numpy.typing import NDArray

UNKNOWN_COLOR = "#aeb8c2"

FloatArray: TypeAlias = "NDArray[np.float64]"


@dataclass
class PlotData:
    times: list[datetime]
    gpu_labels: list[str]
    gpu_percent: FloatArray
    user_labels: list[str]
    user_percent: FloatArray


def prepare_plot_data(directory: Path) -> PlotData:
    """ Preserve unreported users as unknown. """
    entries = utils.load_samples(directory)
    times = [entry.timestamp for entry in entries]
    samples = [entry.gpus for entry in entries]
    metadata = utils.load_metadata(directory)
    observed = {index for gpus in samples if gpus is not None for index, gpu in enumerate(gpus) if gpu is not None}
    # Metadata distinguishes absent array slots from real cards. Without it, retain every observed slot.
    indices = sorted(set(metadata) | observed) if metadata else list(range(max((len(gpus) for gpus in samples if gpus), default=0)))
    capacities = np.array([metadata[index].memory_total if index in metadata else np.nan for index in indices], dtype=float)
    capacities[~np.isfinite(capacities) | (capacities <= 0)] = np.nan

    usernames = sorted({user for gpus in samples if gpus is not None
                        for gpu in gpus if gpu is not None for user in gpu if user != "__all__"})
    user_rows = {user: row for row, user in enumerate(usernames)}
    gpu_values = np.full((len(indices), len(samples)), np.nan)
    user_values = np.full((len(usernames), len(samples)), np.nan)
    for column, gpus in enumerate(samples):
        cards = [gpus[index] if gpus is not None and index < len(gpus) else None for index in indices]
        totals: utils.GpuUsage = {}
        for row, gpu in enumerate(cards):
            if gpu is None: continue
            gpu_values[row, column] = gpu.get("__all__")
            for user, value in gpu.items():
                if user == "__all__": continue
                previous = totals.get(user, 0)
                totals[user] = None if previous is None or value is None else previous + value
        if cards and all(gpu is not None for gpu in cards):
            for user, value in totals.items(): user_values[user_rows[user], column] = value
    server_capacity = capacities.sum() if len(capacities) else np.nan
    return PlotData(
        times=times, gpu_labels=[f"GPU {index}" for index in indices],
        gpu_percent=gpu_values / capacities[:, None] * 100,
        user_labels=usernames, user_percent=user_values / server_capacity * 100,
    )


def build_figure(server: str, data: PlotData) -> "matplotlib.figure.Figure":
    """ Draw true-time display holds and last-sample marks, sharing one percentage scale. """
    times = data.times
    time_edges = mdates.date2num(times)
    heights = [max(2, len(data.gpu_labels)), max(2, len(data.user_labels))]
    fig, axes = plt.subplots(2, 1, figsize=(12, max(4.5, 2 + sum(heights) * 0.35)), sharex=True,
                             layout="constrained", gridspec_kw={"height_ratios": heights})
    cmap = plt.get_cmap("YlOrRd").copy()
    cmap.set_bad(UNKNOWN_COLOR)
    norm = Normalize(vmin=0, vmax=100)
    panels = [
        (data.gpu_labels, data.gpu_percent, "GPU memory / GPU capacity", "No GPUs"),
        (data.user_labels, data.user_percent, "Reported user contribution / total server GPU capacity", "No reported users"),
    ]
    for axis, (labels, values, title, empty_label) in zip(axes, panels):
        if labels:
            rows = np.arange(len(labels))
            if len(times) > 1:
                axis.pcolormesh(time_edges, np.arange(len(labels) + 1) - 0.5,
                                np.ma.masked_invalid(values[:, :-1]), cmap=cmap, norm=norm, shading="flat",
                                edgecolors="#87919b", linewidth=0.4, antialiased=False)
            axis.scatter([times[-1]] * len(labels), rows, c=np.ma.masked_invalid(values[:, -1]),
                         cmap=cmap, norm=norm, marker="s", s=22, edgecolors="#606a73", linewidths=0.5, plotnonfinite=True, clip_on=False)
            axis.set_ylim(len(labels) - 0.5, -0.5)
        else:
            axis.text(0.5, 0.5, empty_label, transform=axis.transAxes, ha="center", va="center", color="#606a73")
        axis.set_yticks(range(len(labels)), labels)
        axis.set_title(title, loc="left", fontsize=11, pad=8)
        axis.spines[["top", "right"]].set_visible(False)

    bounds = (times[0], times[-1]) if len(times) > 1 else (times[0] - timedelta(seconds=30), times[0] + timedelta(seconds=30))
    axes[-1].set_xlim(*bounds)
    locator = mdates.AutoDateLocator(minticks=3, maxticks=7, tz=timezone.utc)
    axes[-1].xaxis.set_major_locator(locator)
    axes[-1].xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator, tz=timezone.utc))
    axes[-1].set_xlabel("UTC")
    fig.suptitle(f"{server} · GPU memory occupancy", fontsize=14, weight="bold")
    fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), ax=list(axes), pad=0.025,
                 fraction=0.025, ticks=[0, 50, 100], label="%")
    fig.supxlabel("Fill: previous-value hold (display assumption, not measured) · Gray: missing · Marks: last sample", fontsize=9)
    return fig


def export_server(directory: Path) -> Path:
    """ Overwrite only visualize.jpg in one server's root. """
    data = prepare_plot_data(directory)
    fig = build_figure(directory.name, data)
    output = directory / "visualize.jpg"
    try:
        fig.savefig(output, dpi=160, facecolor="white")
    finally:
        plt.close(fig)
    return output


def visualize(data_directory: Path) -> list[Path]:
    """ Save one JPEG per server without modifying sample JSON, metadata or locks. """
    data_directory = data_directory.expanduser().resolve()
    if any(utils.sample_paths(data_directory / "sample")):
        directories = [data_directory]
    else:
        directories = [path for path in sorted(data_directory.iterdir()) if path.is_dir()
                       and any(utils.sample_paths(path / "sample"))]
    if not directories: raise ValueError(f"{data_directory}: no server directories with canonical UTC samples")

    return [export_server(directory) for directory in directories]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Render per-server GPU memory and reported user contributions to visualize.jpg")
    parser.add_argument("--data-dir", type=Path, default=utils.DEFAULT_DATA_DIR,
                        help="one server root containing sample/, or a parent containing immediate server directories")
    args = parser.parse_args()
    try:
        print("\n".join(map(str, visualize(args.data_dir))))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"gpu-usage-visualize: {error}\n")
