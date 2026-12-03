"""Compare benchmark runs with identical inputs, limits and repetition counts."""

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from .benchmark import ALGORITHM_LABELS, _save


CONFIGURATION = ["suite", "family", "scenario", "algorithm"]
OUTCOMES = ["truth_match", "repair_valid", "status", "limit_reason", "cost_exact", "optimality_proven",
            "candidates_explored", "alternatives_explored", "expanded", "exact_expanded", "pruned",
            "bound_pruned", "dominance_pruned", "terminal_discarded", "raw_prefix_descendants_pruned",
            "correctly_detected_paradoxes", "false_positive_paradoxes", "missed_paradoxes"]
MEASUREMENTS = ["runtime_seconds", "peak_python_bytes", "peak_resident_bytes"]


def compare_runs(before, after, output, timing=None):
    metadata = [json.loads((folder / "environment.json").read_text(encoding="utf-8")) for folder in (before, after)]
    for field in ("profile", "repetitions", "process_memory", "python", "system", "machine", "libraries"):
        if metadata[0][field] != metadata[1][field]:
            raise ValueError(f"Benchmark settings differ: {field}")
    trials = [pd.read_csv(folder / "raw.csv").set_index([*CONFIGURATION, "trial"]).sort_index()
              for folder in (before, after)]
    fields = ["events", "relations", "scenario_parameters", "max_candidates", "max_seconds",
              "max_alternatives", "max_explored_alternatives"]
    pd.testing.assert_frame_equal(trials[0][fields], trials[1][fields])
    unchanged_outcomes = trials[0][OUTCOMES].eq(trials[1][OUTCOMES]) | (
        trials[0][OUTCOMES].isna() & trials[1][OUTCOMES].isna())
    medians = [frame.groupby(level=CONFIGURATION)[MEASUREMENTS].median() for frame in trials]
    paired = medians[0].add_suffix("_before").join(medians[1].add_suffix("_after"))
    paired["runtime_method"] = "sequential full-profile trials"
    if timing is not None:
        blocks = pd.read_csv(timing).groupby(["scenario", "algorithm"])[["seconds_before", "seconds_after"]].median()
        block_index = paired.index.droplevel(["suite", "family"])
        if set(block_index) != set(blocks.index):
            raise ValueError("Paired timings do not cover the same configurations")
        paired["runtime_seconds_before"] = blocks["seconds_before"].reindex(block_index).to_numpy()
        paired["runtime_seconds_after"] = blocks["seconds_after"].reindex(block_index).to_numpy()
        paired["runtime_method"] = "alternating warmed workers"
    for field in MEASUREMENTS:
        baseline = paired[f"{field}_before"]
        paired[f"{field}_reduction_pct"] = 100 * (1 - paired[f"{field}_after"] / baseline.where(baseline > 0))
    paired["outcomes_match"] = unchanged_outcomes.all(axis=1).groupby(level=CONFIGURATION).all()
    paired["before_sha"] = metadata[0]["source_sha"]
    paired["after_sha"] = metadata[1]["source_sha"]
    paired.to_csv(output / "comparison.csv")

    panels = [(field, title) for field, title in zip(
        MEASUREMENTS, ("Runtime", "Traced Python peak", "Process resident peak"), strict=True)
        if paired[f"{field}_reduction_pct"].notna().any()]
    figure, axes = plt.subplots(1, len(panels), squeeze=False, figsize=(4.4 * len(panels), 3.8),
                                layout="constrained")
    for axis, (field, title) in zip(axes[0], panels, strict=True):
        values = paired.groupby(level="algorithm")[f"{field}_reduction_pct"].median().reindex(ALGORITHM_LABELS)
        values = values.dropna().rename(index=ALGORITHM_LABELS)
        axis.barh(values.index, values, color=["#196096" if value >= 0 else "#956021" for value in values])
        axis.invert_yaxis()
        axis.axvline(0, color="#526481", linewidth=0.8)
        axis.set(xlabel="Change relative to baseline (% reduction)", title=title)
        axis.grid(axis="x", alpha=0.18)
    figure.suptitle("Median of per-configuration changes")
    (output / "figures").mkdir(parents=True, exist_ok=True)
    _save(figure, output / "figures" / "optimization_comparison.png")
    return paired


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--timing", type=Path, help="Use paired warmed-worker timing instead of the raw run timings")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    comparison = compare_runs(args.before, args.after, args.output, args.timing)
    print(f"Compared {len(comparison)} configurations; {int(comparison.outcomes_match.sum())} identical outcomes.")
