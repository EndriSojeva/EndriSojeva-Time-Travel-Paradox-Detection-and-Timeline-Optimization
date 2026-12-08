"""Run reproducible detection and repair trials, and export CSV and PNG evidence."""

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import tracemalloc
from collections import Counter
from dataclasses import asdict
from fractions import Fraction
from functools import partial
from importlib.metadata import version
from math import perm
from pathlib import Path
from time import perf_counter

import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

from timetravel.algorithms.dfs import find_cycle
from timetravel.algorithms.kosaraju import kosaraju_components
from timetravel.algorithms.tarjan import strongly_connected_components
from timetravel.detection import detect_paradoxes
from timetravel.repair import EditKind, RepairEdit, SearchLimits, default_edits, repair_timeline
from timetravel.scenarios import load_scenario

from .generate_scenarios import ScenarioSpec, generate_overlapping_conflicts, generate_scenario, generate_sparse_timeline
from .process_memory import measure_peak

ALGORITHM_LABELS = {"dfs": "DFS", "tarjan": "Tarjan", "detector": "Detector",
                    "greedy": "Greedy", "branch_and_bound": "Branch-and-Bound"}
ALGORITHM_COLORS = dict(zip(ALGORITHM_LABELS, ("#196096", "#956021", "#704298", "#956021", "#196096"), strict=True))
PROFILES = ("full", "comparison", "smoke", "scaling")
SCALING_SIZES = (2_000, 10_000, 50_000, 100_000)
OVERLAP_SIZES = (6, 10, 14)


def _samples(functions, repetitions, process_memory):
    """Alternate algorithm order, and measure allocations on an untimed replay."""
    for repetition in range(1, repetitions + 1):
        names = list(functions)
        if repetition % 2 == 0:
            names.reverse()
        for name in names:
            call = functions[name]
            start = perf_counter()
            result = call()
            elapsed = perf_counter() - start
            tracemalloc.start()
            try:
                replay = call()
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            resident = measure_peak(call) if process_memory else None
            yield name, repetition, result, replay, elapsed, peak, resident


def raw_prefix_count(size):
    return sum(perm(size, length) for length in range(1, size + 1))


def _percent(numerator, denominator):
    return 100 * numerator / denominator if denominator else None


def exhaustive_oracle(graph, rules, edits, protected=()):
    """Count feasible-prefix search attempts without any pruning, up to six edits."""
    if len(edits) > 6:
        raise ValueError("Oracle is limited to six options")
    attempts = 0
    protected_set = frozenset(protected)

    def visit(current, remaining):
        nonlocal attempts
        if detect_paradoxes(current, rules).consistent:
            return Fraction(0)
        best = None
        for index, edit in enumerate(remaining):
            attempts += 1
            try:
                applied = edit.apply(current, protected_set)
            except ValueError:
                continue
            suffix = visit(applied.graph, remaining[:index] + remaining[index + 1:])
            if suffix is not None:
                cost = Fraction(str(applied.cost)) + suffix
                best = cost if best is None else min(best, cost)
        return best

    return visit(graph, tuple(edits)), attempts


def _graph_fields(graph):
    return {"events": len(graph), "relations": graph.number_of_edges(), "edge_density": nx.density(graph)}


def _detection_cases(profile):
    if profile == "smoke":
        sizes, densities, seeds = (10,), (0.005,), (42,)
    elif profile == "comparison":
        sizes, densities, seeds = (10, 100, 400), (0.005, 0.025), (42,)
    else:
        sizes, densities, seeds = (10, 100, 500, 2_000), (0.005, 0.025), (42, 73)
    for size in sizes:
        for density in densities:
            for seed in seeds:
                yield f"dag-{size}-{density:g}-{seed}", "dag", ScenarioSpec(size, density, seed)
    yield "consistent-travel", "travel", ScenarioSpec(40, 0.035, 42, trips=10)
    yield "mixed-paradoxes", "mixed", ScenarioSpec(40, 0.035, 73, conflicts=6, trips=8, protected=3)
    yield "random-backward", "random", ScenarioSpec(100, 0.04, 73, conflicts=3, random_back_edges=12)


def score_violations(violations, expected):
    """Compare identities with multiplicity, ignoring presentation order and prose."""
    observed = Counter((v.rule, tuple(sorted(v.event_ids)), tuple(sorted(v.relations))) for v in violations)
    truth = Counter(expected)
    return {"correctly_detected_paradoxes": (observed & truth).total(),
            "false_positive_paradoxes": (observed - truth).total(),
            "missed_paradoxes": (truth - observed).total(),
            "detected_paradoxes": observed.total()}


def _detection_workloads(profile, examples):
    if profile == "scaling":
        for size in SCALING_SIZES:
            graph, cycles, truth = generate_sparse_timeline(size)
            yield f"sparse-{size}", "sparse-planted", graph, None, None, None, {"size": size}, cycles, truth
        return
    for name, family, spec in _detection_cases(profile):
        scenario = generate_scenario(spec)
        truth = [("exclusive_state", tuple(sorted((f"e{i}", f"e{i+1}"))), ())
                 for i in range(0, 2 * spec.conflicts, 2)]
        yield name, family, scenario.graph, None, spec.seed, spec.edge_probability, asdict(spec), scenario.expected_cycles, truth
    scenario = load_scenario(examples / "grandfather_paradox.json")
    yield "grandfather-detection", "fixture", scenario.graph, scenario.constraints, None, None, {"fixture": "grandfather_paradox"}, 1, [
        ("causal_prerequisite", ("e0", "e1"), (("e0", "e1"),)),
        ("event_precondition", ("e0", "e2"), ()),
    ]


def _detection_rows(profile, repetitions, examples, process_memory, *, methods=("dfs", "tarjan", "detector")):
    for name, family, graph, rules, seed, probability, parameters, expected_cycles, truth in _detection_workloads(profile, examples):
        reference = {frozenset(group) for group in nx.strongly_connected_components(graph)}
        cyclic_count = sum(len(group) > 1 or any(graph.has_edge(node, node) for node in group) for group in reference)
        if expected_cycles is not None and expected_cycles != cyclic_count:
            raise AssertionError(f"Generated truth disagrees with NetworkX: {name}")
        functions = {"dfs": partial(find_cycle, graph), "tarjan": partial(strongly_connected_components, graph),
                     "kosaraju": partial(kosaraju_components, graph),
                     "detector": partial(detect_paradoxes, graph, rules)}
        selected = {method: functions[method] for method in methods}
        for method, trial, result, replay, elapsed, peak, resident in _samples(selected, repetitions, process_memory):
            scores = {}
            if method == "dfs":
                correct = (result is not None) == bool(cyclic_count) and (result is None or (
                    result[0] == result[-1] and all(graph.has_edge(a, b) for a, b in zip(result, result[1:]))))
            elif method in {"tarjan", "kosaraju"}:
                correct = {frozenset(group) for group in result} == reference
            else:
                scores = score_violations(result.violations, truth)
                correct = (len(result.cyclic_components) == cyclic_count
                           and not (scores["false_positive_paradoxes"] or scores["missed_paradoxes"])
                           and result.consistent == (not truth))
            if result != replay:
                raise AssertionError(f"Detection result changed between replays: {name}/{method}")
            if profile == "scaling" and not correct:
                raise AssertionError(f"Scaling detection disagrees with the reference: {name}/{method}")
            yield {"suite": "detection", "scenario": name, "family": family, "algorithm": method,
                   **_graph_fields(graph), "seed": seed, "edge_probability": probability,
                   "scenario_parameters": json.dumps(parameters), "trial": trial, "runtime_seconds": elapsed,
                   "peak_python_bytes": peak, "peak_resident_bytes": resident, "cyclic_components": cyclic_count,
                   "contradictions": len(truth), "truth_match": correct, **scores,
                   "truth_source": "declared+networkx" if expected_cycles is not None else "networkx+declared_states"}


def _repair_cases(profile, examples):
    standard = SearchLimits(4_000, 8.0, 1)
    if profile == "scaling":
        limits = SearchLimits(800, 20, 1)
        for name, known in (("repair_tradeoff", 5), ("overlapping_trips", 2)):
            scenario = load_scenario(examples / f"{name}.json")
            catalog = default_edits(scenario.graph) if scenario.repair_edits is None else scenario.repair_edits
            yield name, "fixture", scenario.graph, scenario.constraints, catalog, (), limits, {"known_minimum": known}
        for size in OVERLAP_SIZES:
            graph = generate_overlapping_conflicts(size)
            yield f"conflict-ring-{size}", "conflict-ring", graph, None, default_edits(graph), (), limits, {
                "size": size, "known_minimum": size // 2,
            }
        return
    for name, fixture, protected, limits in (
        ("repair_tradeoff", "repair_tradeoff", (), standard),
        ("grandfather", "grandfather_paradox", (), standard),
        ("consistent_loop", "consistent_loop", (), standard),
        ("protected", "contradictory_timeline", ("report_a", "report_b"), standard),
        ("candidate_limit", "repair_tradeoff", (), SearchLimits(4, 8, 1)),
        ("alternative_limit", "contradictory_timeline", (), SearchLimits(4_000, 8, 2, 1)),
        ("time_limit", "repair_tradeoff", (), SearchLimits(4_000, 0, 1)),
    ):
        scenario = load_scenario(examples / f"{fixture}.json")
        yield name, "fixture", scenario.graph, scenario.constraints, default_edits(scenario.graph, protected), \
            protected, limits, {"fixture": fixture}
    groups = (1, 2) if profile == "smoke" else (1, 2, 3, 4, 5)
    for count in groups:
        spec = ScenarioSpec(10, 0.05, 42 + count, conflicts=count, protected=1 if count < 5 else 0)
        scenario = generate_scenario(spec)
        edits = tuple(RepairEdit(EditKind.REMOVE_EVENT, node) for node in scenario.conflict_events)
        yield f"{count}-conflicts", "conflict-sweep", scenario.graph, None, edits, scenario.protected_events, \
            SearchLimits(1000, 8, 1), asdict(spec)


def _repair_rows(profile, repetitions, examples, process_memory):
    for name, family, graph, rules, edits, protected, limits, parameters in _repair_cases(profile, examples):
        initial = detect_paradoxes(graph, rules)
        has_oracle = len(edits) <= 6
        oracle, oracle_attempts = exhaustive_oracle(graph, rules, edits, protected) if has_oracle else (None, None)
        known = parameters.get("known_minimum", oracle)
        if has_oracle and oracle != known:
            raise AssertionError(f"Declared minimum disagrees with exhaustive search: {name}")
        tiny = len(edits) <= 8
        functions = {method: partial(repair_timeline,
            graph, rules, edits=edits, protected_events=protected, method=method,
            limits=limits, track_prefix_pruning=tiny and method == "branch_and_bound",
        ) for method in ("greedy", "branch_and_bound")}
        for method, trial, result, replay, elapsed, peak, resident in _samples(functions, repetitions, process_memory):
            valid = result.best is None or detect_paradoxes(result.best.graph, rules).consistent
            cost = result.best.total_cost if result.best else None
            # The pinned baseline predates numeric certificates.
            lower = getattr(result, "cost_lower_bound", None)
            proven = getattr(result, "minimum_cost_proven", result.optimality_proven)
            if not valid or ((has_oracle or known is not None) and proven and cost != known):
                raise AssertionError(f"Invalid or mismatched repair: {name}/{method}")
            if known is not None and ((lower is not None and lower > known) or (cost is not None and cost < known)):
                raise AssertionError(f"Repair cost bounds exclude the known optimum: {name}/{method}")
            if result.status == "no_solution" and known is not None:
                raise AssertionError(f"Missed feasible repair: {name}")
            stats = result.metrics
            cuts = stats.bound_pruned + stats.dominance_pruned
            total_raw = raw_prefix_count(len(edits)) if tiny and method == "branch_and_bound" else None
            skipped = stats.raw_prefix_descendants_pruned
            yield {"suite": "repair", "scenario": name, "family": family, "algorithm": method,
                   **_graph_fields(graph), "seed": parameters.get("seed"), "scenario_parameters": json.dumps(parameters),
                   "trial": trial, "runtime_seconds": elapsed, "peak_python_bytes": peak,
                   "peak_resident_bytes": resident, "repair_valid": valid if result.best else None,
                   "cyclic_components": len(initial.cyclic_components), "contradictions": len(initial.violations),
                   "cost": float(cost) if cost is not None else None, "cost_exact": str(cost) if cost is not None else None,
                   "optimality_proven": result.optimality_proven, "status": result.status.value,
                   "minimum_cost_proven": proven,
                   "known_minimum_cost": str(known) if known is not None else None,
                   "cost_lower_bound": str(lower) if lower is not None else None,
                   "cost_upper_bound": str(cost) if cost is not None else None,
                   "limit_reason": result.limit_reason, "memory_replay_status": replay.status.value,
                   "memory_replay_candidates": replay.metrics.candidates_explored, "catalog_entries": len(edits),
                   "protected_events": json.dumps(protected), "max_candidates": limits.max_candidates,
                   "max_seconds": limits.max_seconds, "max_alternatives": limits.max_alternatives,
                   "max_explored_alternatives": limits.max_explored_alternatives,
                   "greedy_preview_enabled": method == "branch_and_bound",
                   "candidates_explored": stats.candidates_explored, "expanded": stats.expanded,
                   "alternatives_explored": stats.alternatives_explored, "terminal_discarded": stats.terminal_discarded,
                   "pruned": stats.pruned, "invalid": stats.invalid, "greedy_candidates": stats.greedy_candidates,
                   "exact_expanded": stats.exact_expanded, "bound_pruned": stats.bound_pruned,
                   "dominance_pruned": stats.dominance_pruned,
                   "exact_prefix_discard_share_pct": _percent(cuts, cuts + stats.exact_expanded),
                   "raw_prefix_space": total_raw, "raw_prefix_descendants_pruned": skipped,
                   "raw_prefix_space_pruned_pct": _percent(skipped, total_raw) if skipped is not None else None,
                   "oracle_checked": has_oracle, "oracle_cost_exact": str(oracle) if oracle is not None else None,
                   "oracle_attempts": oracle_attempts}


def summarize(frame):
    keys = ["suite", "scenario", "family", "algorithm"]
    numeric = ("runtime_seconds", "peak_python_bytes", "peak_resident_bytes", "cost", "expanded",
               "candidates_explored", "pruned", "exact_expanded", "bound_pruned", "dominance_pruned",
               "exact_prefix_discard_share_pct", "raw_prefix_space_pruned_pct", "oracle_attempts",
               "alternatives_explored", "terminal_discarded", "correctly_detected_paradoxes",
               "false_positive_paradoxes", "missed_paradoxes", "detected_paradoxes")
    fields = ("events", "relations", "edge_density", "edge_probability", "contradictions", "cyclic_components",
              "truth_source", "catalog_entries", "max_candidates", "max_seconds", "oracle_cost_exact")
    rows = []
    for group_keys, group in frame.groupby(keys, sort=False):
        row = dict(zip(keys, group_keys, strict=True)) | {field: group[field].iloc[0] for field in fields}
        row["trials"] = len(group)
        row["correct_trials"] = int(group["truth_match"].eq(True).sum()) if row["suite"] == "detection" else None
        row["proven_trials"] = int(group["optimality_proven"].eq(True).sum()) if row["suite"] == "repair" else None
        row["certified_minimum_trials"] = (int(group["minimum_cost_proven"].eq(True).sum())
                                           if row["suite"] == "repair" else None)
        row["statuses"] = json.dumps(dict(Counter(group["status"].dropna())))
        for metric in numeric:
            sample = group[metric].dropna()
            for label, q in (("min", 0), ("q1", 0.25), ("median", 0.5), ("q3", 0.75), ("max", 1)):
                row[f"{metric}_{label}"] = sample.quantile(q) if len(sample) else None
        rows.append(row)
    return pd.DataFrame(rows)


def _save(fig, path):
    fig.savefig(path, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def write_figures(frame, summary, output):
    scaling = frame["family"].eq("sparse-planted").any()
    detection = frame[frame["family"] == ("sparse-planted" if scaling else "dag")]
    panels = [("runtime_seconds", 1_000, "Runtime (ms)"),
              ("peak_python_bytes", 1 / 1024, "Traced Python peak (KiB)")]
    if detection["peak_resident_bytes"].notna().any():
        panels.append(("peak_resident_bytes", 1 / 1024**2, "Process resident peak (MiB)"))
    fig, axes = plt.subplots(1, len(panels), figsize=(4.6 * len(panels), 4), layout="constrained")
    dense_probability = detection["edge_probability"].max()
    for ax, (field, scale, label) in zip(axes, panels, strict=True):
        for (method, density), group in detection.groupby(["algorithm", "edge_probability"], dropna=False):
            stats = group.groupby("events")[field].quantile([0.25, 0.5, 0.75]).unstack() * scale
            color = ALGORITHM_COLORS[method]
            style = "o-" if scaling or density == dense_probability else "s--"
            label_text = ALGORITHM_LABELS[method] if scaling else f"{ALGORITHM_LABELS[method]} · p={density:g}"
            ax.plot(stats.index, stats[0.5], style, color=color, label=label_text)
            ax.fill_between(stats.index, stats[0.25], stats[0.75], color=color, alpha=0.12)
        ax.set(xlabel="Events", ylabel=label, xscale="log",
               yscale="linear" if field == "peak_resident_bytes" else "log")
        event_counts = sorted(detection["events"].unique())
        ax.set_xticks(event_counts, [f"{count:,}" for count in event_counts])
        ax.grid(axis="y", alpha=0.22)
    axes[0].legend(fontsize=7, loc="best", ncols=2)
    graph_label = "Sparse graphs with planted cycles" if scaling else "Acyclic graphs"
    fig.suptitle(f"{graph_label} · median and interquartile range")
    _save(fig, output / "detection_scaling.png")

    chosen = summary[summary["scenario"].isin(["repair_tradeoff", "grandfather", "consistent_loop", "overlapping_trips"])]
    cost = chosen.pivot(index="scenario", columns="algorithm", values="cost_median")
    fig, ax = plt.subplots(figsize=(7, 3.7), layout="constrained")
    cost = cost.rename(index={"repair_tradeoff": "Cost trade-off", "grandfather": "Grandfather paradox",
                              "consistent_loop": "Consistent loop", "overlapping_trips": "Overlapping trips"},
                       columns=ALGORITHM_LABELS)
    cost.plot.bar(ax=ax, rot=0, color=[ALGORITHM_COLORS["branch_and_bound"], ALGORITHM_COLORS["greedy"]])
    for bars in ax.containers:
        ax.bar_label(bars, fmt="%g", padding=3)
    ax.margins(y=0.18)
    ax.grid(axis="y", alpha=0.22)
    ax.set(xlabel="Scenario", ylabel="Median feasible cost (units)", title="Repair costs on reference fixtures")
    _save(fig, output / "repair_costs.png")

    sweep = summary[summary["family"] == ("conflict-ring" if scaling else "conflict-sweep")].sort_values("contradictions")
    fig, axes = plt.subplots(1, 3, figsize=(13.8, 3.7), layout="constrained")
    for name, group in sweep.groupby("algorithm"):
        axes[0].plot(group["contradictions"], group["candidates_explored_median"], "o-",
                     color=ALGORITHM_COLORS[name], label=ALGORITHM_LABELS[name])
    exact = sweep[sweep["algorithm"] == "branch_and_bound"]
    axes[1].plot(exact["contradictions"], exact["exact_expanded_median"], "o-", color="#196096", label="Expanded")
    cuts = (frame[frame["algorithm"] == "branch_and_bound"]
            .assign(exact_cuts=lambda frame: frame["bound_pruned"] + frame["dominance_pruned"])
            .groupby("scenario")["exact_cuts"].median())
    axes[1].plot(exact["contradictions"], exact["scenario"].map(cuts), "s--", color="#956021", label="Pruned")
    axes[2].plot(exact["contradictions"], exact["exact_prefix_discard_share_pct_median"], "o-",
                 color="#196096", label="Exact decisions")
    axes[2].plot(exact["contradictions"], exact["raw_prefix_space_pruned_pct_median"], "s--",
                 color="#956021", label="Raw prefixes (small catalogs)")
    axes[0].set(ylabel="Median candidate attempts", xlabel="Initial contradictions", yscale="log")
    axes[1].set(ylabel="Median exact-search state count", xlabel="Initial contradictions", yscale="symlog")
    axes[2].set(ylabel="Pruning share (%)", xlabel="Initial contradictions", ylim=(0, 100))
    for ax in axes:
        ax.set_xticks(sorted(sweep["contradictions"].unique()))
        ax.grid(axis="y", alpha=0.22)
        ax.legend(fontsize=8, loc="best")
    fig.suptitle("Repair demand as the number of conflicts increases")
    _save(fig, output / "repair_search.png")


def run_benchmark(output, *, profile="full", repetitions=3, source_sha=None, examples=None, process_memory=False):
    if profile not in PROFILES or type(repetitions) is not int or repetitions < 1:
        raise ValueError("Invalid benchmark profile or repetition count")
    if tracemalloc.is_tracing():
        raise RuntimeError("Stop existing tracemalloc tracing before benchmarking")
    harness = (subprocess.run(["git", "rev-parse", "HEAD"], text=True, capture_output=True)
               if shutil.which("git") else None)
    harness_sha = harness.stdout.strip() if harness is not None and harness.returncode == 0 else None
    source_dirty = False
    if source_sha is None:
        if harness_sha is None:
            raise ValueError("Run from a Git checkout or provide the measured source SHA")
        source_sha = harness_sha
        source_dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], text=True).strip())
    if re.fullmatch(r"[0-9a-f]{40}", source_sha) is None:
        raise ValueError("A full Git SHA is required")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    examples = Path(examples) if examples is not None else Path(__file__).resolve().parents[1] / "data" / "examples"
    rows = [*_detection_rows(profile, repetitions, examples, process_memory),
            *_repair_rows(profile, repetitions, examples, process_memory)]
    frame = pd.DataFrame(rows)
    summary = summarize(frame)
    frame.insert(0, "source_sha", source_sha)
    summary.insert(0, "source_sha", source_sha)
    figures = output / "figures"
    figures.mkdir(exist_ok=True)
    frame.to_csv(output / "raw.csv", index=False)
    summary.to_csv(output / "summary.csv", index=False)
    (output / "environment.json").write_text(json.dumps({
        "source_sha": source_sha, "source_dirty": source_dirty, "profile": profile, "repetitions": repetitions,
        "harness_sha": harness_sha,
        "process_memory": "isolated worker lifetime peak" if process_memory else "disabled",
        "python": platform.python_version(), "system": platform.platform(), "machine": platform.machine(),
        "logical_cpus": os.cpu_count(), "environment": "kaggle" if Path("/kaggle/working").is_dir() else "local",
        "libraries": {name: version(name) for name in ("networkx", "numpy", "pandas", "matplotlib")},
    }, indent=2) + "\n", encoding="utf-8")
    write_figures(frame, summary, figures)
    return frame, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/latest"))
    parser.add_argument("--profile", choices=PROFILES, default="full")
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--process-memory", action="store_true", help="Measure resident peak in isolated workers")
    parser.add_argument("--source-sha", help="Commit of the measured package when loaded from another checkout")
    args = parser.parse_args()
    frame, summary = run_benchmark(args.output, profile=args.profile, repetitions=args.repetitions,
                                   process_memory=args.process_memory, source_sha=args.source_sha)
    print(f"Saved {len(frame)} trials and {len(summary)} summaries to {args.output}")

if __name__ == "__main__":
    main()
