"""Measure large sparse graphs or compare the four repair methods on matched cases."""

import argparse
import json
import platform
import subprocess
from functools import partial
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from statistics import median
from time import perf_counter

from timetravel.detection import detect_paradoxes, explain_travel
from timetravel.graph import event_attributes
from timetravel.measurement import peak_resident_bytes
from timetravel.models import Event
from timetravel.repair import SearchLimits, default_edits, repair_timeline

from .benchmark import _repair_cases, _samples, score_violations
from .generate_scenarios import generate_overlapping_conflicts, generate_sparse_timeline


def detection_run(size, repetitions, profile):
    # The million-event profile uses a sparse chain to keep peak memory bounded.
    steps = (1,) if size >= 1_000_000 else (1, 2, 5)
    graph, cycles, truth = generate_sparse_timeline(size, steps=steps)
    samples = []
    for _ in range(repetitions):
        start = perf_counter()
        report = detect_paradoxes(graph)
        elapsed = perf_counter() - start
        score = score_violations(report.violations, truth)
        if (len(report.cycles) != cycles or score["false_positive_paradoxes"] or score["missed_paradoxes"]
                or any(not graph.has_edge(*edge) for witness in report.cycles for edge in witness.relations)):
            raise AssertionError("Detection disagrees with the planted scenario")
        # The largest traversal peak is sampled before generating per-trip views.
        resident = peak_resident_bytes()
        start = perf_counter()
        evidence = explain_travel(graph, report)
        route_seconds = perf_counter() - start
        if len(evidence) != cycles or any(item.cycle is None for item in evidence):
            raise AssertionError("Per-trip witnesses did not match the planted travel edges")
        samples.append({"seconds": elapsed, "resident_bytes": resident,
                        "trip_evidence_seconds": route_seconds, **score})
        del report, evidence
    if profile:
        import cProfile
        import pstats
        profiler = cProfile.Profile()
        profiler.runcall(detect_paradoxes, graph)
        pstats.Stats(profiler).strip_dirs().sort_stats("cumulative").print_stats(12)
    return {"events": size, "relations": graph.number_of_edges(), "forward_steps": steps,
            "cyclic_components": cycles, "median_seconds": median(row["seconds"] for row in samples),
            "samples": samples}


def repair_run(examples, repetitions, *, expanded=False):
    cases = list(_repair_cases("scaling", examples))
    scenario = next(case for case in cases if case[0] == "conflict-ring-14")
    cases.append(("conflict-ring-14-no-time", *scenario[1:5], scenario[5], SearchLimits(800, 0, 1), scenario[7]))
    if expanded:
        names = {case[0] for case in cases}
        cases.extend(case for case in _repair_cases("full", examples) if case[0] not in names)
        for size, conflicts in ((50, 14), (100, 20), (200, 30)):
            graph = generate_overlapping_conflicts(conflicts)
            catalog = default_edits(graph)
            for index in range(conflicts, size):
                event = Event(f"e{index}", f"Context {index}", index)
                graph.add_node(event.id, **event_attributes(event))
            cases.append((f"large-repair-{size}", "conflict-ring", graph, None, catalog,
                          (), SearchLimits(150, 4, 1), {"known_minimum": conflicts // 2}))
    rows = []
    for name, _, graph, rules, edits, protected, limits, parameters in cases:
        truth = parameters.get("known_minimum")
        methods = ("greedy", "beam_search", "branch_and_bound", "ilp")
        functions = {method: partial(repair_timeline, graph, rules, edits=edits, protected_events=protected,
                                     method=method, limits=limits) for method in methods}
        for method, trial, result, _, elapsed, python_peak, resident in _samples(functions, repetitions, True):
            upper = result.cost_upper_bound
            lower = result.cost_lower_bound
            contradicts_truth = truth is not None and (
                (lower is not None and lower > truth) or (upper is not None and upper < truth)
                or (result.minimum_cost_proven and upper != truth) or result.status == "no_solution")
            if contradicts_truth or (result.best and not detect_paradoxes(result.best.graph, rules).consistent):
                raise AssertionError(f"Invalid repair or bounds: {name}/{method}")
            rows.append({"scenario": name, "trial": trial, "method": method, "method_used": result.method_used,
                         "events": len(graph), "catalog_entries": len(edits), "known_minimum": truth,
                         "max_edit_attempts": limits.max_candidates, "max_seconds": limits.max_seconds,
                         "max_alternatives": limits.max_alternatives, "status": result.status,
                         "limit": result.limit_reason, "minimum_proven": result.minimum_cost_proven,
                         "lower": str(lower) if lower is not None else None,
                         "upper": str(upper) if upper is not None else None,
                         "attempts": result.metrics.candidates_explored, "seconds": elapsed,
                         "python_peak_bytes": python_peak, "resident_bytes": resident})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=("detection", "repair", "repair-performance"))
    parser.add_argument("--size", type=int, default=200_000)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--source-sha")
    parser.add_argument("--profile", action="store_true", help="Print detector hotspots after measurement")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.size < 16 or args.repetitions < 1:
        parser.error("Use at least 16 events and one repetition")
    try:
        scipy = version("scipy")
    except PackageNotFoundError:
        scipy = None
    revision = args.source_sha or subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    suite = (detection_run(args.size, args.repetitions, args.profile) if args.suite == "detection"
             else repair_run(Path(__file__).resolve().parents[1] / "data" / "examples", args.repetitions,
                             expanded=args.suite == "repair-performance"))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"source_sha": revision, "python": platform.python_version(),
                                       "platform": platform.platform(), "networkx": version("networkx"),
                                       "scipy": scipy, "samples": suite}, indent=2) + "\n", encoding="utf8")
    print(args.output)


if __name__ == "__main__":
    main()
