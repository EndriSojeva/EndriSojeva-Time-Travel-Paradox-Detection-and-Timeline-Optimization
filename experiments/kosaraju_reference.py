"""Measure Kosaraju separately on the published full detection workloads."""

import json
import platform
from pathlib import Path
from subprocess import check_output

import pandas as pd

from .benchmark import _detection_rows


def main():
    root = Path(__file__).resolve().parents[1]
    output = root / "results" / "reference"
    baseline = pd.read_csv(output / "raw.csv", low_memory=False)
    baseline = baseline[baseline["algorithm"] == "tarjan"]
    repetitions = int(baseline["trial"].max())
    rows = pd.DataFrame(_detection_rows("full", repetitions, root / "data" / "examples", True, methods=("kosaraju",)))
    keys = ["scenario", "family", "events", "relations", "seed", "edge_probability", "scenario_parameters",
            "cyclic_components", "contradictions", "trial"]
    pd.testing.assert_frame_equal(rows[keys].sort_values(keys).reset_index(drop=True),
                                  baseline[keys].sort_values(keys).reset_index(drop=True), check_dtype=False)
    if not rows["truth_match"].all():
        raise AssertionError("Kosaraju disagrees with NetworkX")
    summary = rows.groupby(["suite", "scenario", "algorithm", "events", "relations"], as_index=False).agg(
        runtime_seconds_median=("runtime_seconds", "median"),
        peak_python_bytes_median=("peak_python_bytes", "median"),
        peak_resident_bytes_median=("peak_resident_bytes", "median"),
        correct_trials=("truth_match", "sum"),
        trials=("truth_match", "size"),
    )
    rows.to_csv(output / "kosaraju_raw.csv", index=False)
    summary.to_csv(output / "kosaraju_summary.csv", index=False)
    metadata = {"reference_source_sha": baseline["source_sha"].iloc[0],
                "base_sha": check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
                "python": platform.python_version(), "system": platform.platform(), "repetitions": repetitions}
    (output / "kosaraju_environment.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(f"Verified {len(rows)} trials across {len(summary)} configurations")


if __name__ == "__main__":
    main()
