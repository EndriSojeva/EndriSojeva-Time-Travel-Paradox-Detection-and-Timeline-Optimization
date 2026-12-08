"""Render supplementary English figures from the published benchmark files."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


def main():
    root = Path(__file__).resolve().parents[1] / "results"
    output = root / "reference" / "figures"
    timing = pd.read_csv(root / "scaling" / "paired_timing.csv")
    detector = timing[timing["algorithm"] == "detector"].copy()
    detector["events"] = detector["scenario"].str.rsplit("-", n=1).str[-1].astype(int)
    times = detector.groupby("events")[["seconds_before", "seconds_after"]].median() * 1000
    fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
    ax.plot(times.index, times["seconds_before"], "o--", color="#925516", label="Baseline")
    ax.plot(times.index, times["seconds_after"], "o-", color="#124f80", label="Improved")
    ax.set(xscale="log", yscale="log", xlabel="Events", ylabel="Median runtime (ms)",
           title="Full detector on matched sparse timelines")
    ax.set_xticks(times.index, [f"{n:,}" for n in times.index])
    ax.grid(axis="y", alpha=0.22)
    ax.legend(title="Three paired trials per size")
    fig.savefig(output / "paired_detector_runtime.png", dpi=180, facecolor="white")
    plt.close(fig)

    rows = pd.read_json(root / "final" / "repair-performance.json", typ="series")["samples"]
    repair = pd.DataFrame(rows)
    rings = repair[repair["scenario"].isin(["conflict-ring-6", "conflict-ring-10", "conflict-ring-14"])].copy()
    rings["runtime_ms"] = rings["seconds"] * 1000
    selected = ["conflict-ring-14", "large-repair-50", "large-repair-100", "large-repair-200"]
    repair = repair[repair["scenario"].isin(selected)].copy()
    repair["runtime_ms"] = repair["seconds"] * 1000
    repair["resident_mib"] = repair["resident_bytes"] / 1024**2
    labels = {"greedy": "Greedy", "beam_search": "Beam Search",
              "branch_and_bound": "Branch-and-Bound", "ilp": "ILP"}
    palette = ["#a34b17", "#087e78", "#124f80", "#7134a5"]

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), layout="constrained")
    for ax, field, ylabel in zip(axes, ("runtime_ms", "resident_mib"),
                                  ("Execution time (ms)", "Resident peak (MiB)"), strict=True):
        table = repair.pivot_table(index="events", columns="method", values=field, aggfunc="median")
        table[list(labels)].rename(columns=labels).plot.bar(ax=ax, color=palette, rot=0, legend=False)
        ax.set(xlabel="Events", ylabel=ylabel)
        ax.grid(axis="y", alpha=0.22)
    axes[0].legend(ncols=2, fontsize=8, loc="upper left")
    fig.suptitle("Repair resources by workload · one trial per method and size")
    fig.savefig(output / "repair_resources_by_size.png", dpi=180, facecolor="white")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), layout="constrained")
    for ax, field, ylabel in zip(axes, ("attempts", "runtime_ms"),
                                  ("Edit attempts", "Execution time (ms)"), strict=True):
        for (method, label), color, marker in zip(labels.items(), palette, ("o", "s", "^", "D"), strict=True):
            # These selected rings use the requested solver for all four series.
            group = rings[rings["method"] == method].sort_values("events")
            if not group["method_used"].eq(method).all():
                raise ValueError(f"Conflict-ring evidence uses a fallback for {label}")
            ax.plot(group["events"], group[field], marker=marker, color=color, label=label)
        ax.set(xlabel="Overlapping conflicts", ylabel=ylabel)
        ax.set_xticks(sorted(rings["events"].unique()))
        ax.grid(axis="y", alpha=0.22)
    axes[1].legend(ncols=2, fontsize=8, loc="upper left")
    fig.suptitle("Four repair methods on conflict rings · one trial per method and size")
    fig.supxlabel("800-attempt limit. ILP counts edits replayed for validation.", fontsize=9)
    fig.savefig(output / "four_method_conflict_rings.png", dpi=180, facecolor="white")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.5), layout="constrained")
    (repair.pivot_table(index="events", columns="method", values="attempts", aggfunc="median")[list(labels)]
     .rename(columns=labels).plot.bar(ax=ax, color=palette, rot=0))
    ax.set(xlabel="Events", ylabel="Edit attempts", title="Repair search work by workload")
    ax.grid(axis="y", alpha=0.22)
    ax.text(0, -0.18, "Limits: 800 attempts at 14 events; 150 at larger sizes. ILP counts replayed edits.",
            transform=ax.transAxes, fontsize=8)
    fig.savefig(output / "repair_attempts_by_size.png", dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
