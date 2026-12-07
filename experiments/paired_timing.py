"""Compare warm runtimes by alternating between two source checkouts."""

import argparse
import csv
import json
import os
import subprocess
import sys
from contextlib import ExitStack
from functools import partial
from pathlib import Path
from time import perf_counter

from experiments.benchmark import _detection_workloads, _repair_cases
from timetravel.algorithms.dfs import find_cycle
from timetravel.algorithms.tarjan import strongly_connected_components
from timetravel.detection import detect_paradoxes
from timetravel.repair import repair_timeline


def worker(profile="full"):
    examples = (Path(__file__).resolve().parents[1] / "data" / "examples"
                if profile == "scaling" else Path("data/examples"))
    calls = {}
    for name, _, graph, rules, *_ in _detection_workloads(profile, examples):
        calls[name, "dfs"] = partial(find_cycle, graph)
        calls[name, "tarjan"] = partial(strongly_connected_components, graph)
        calls[name, "detector"] = partial(detect_paradoxes, graph, rules)
    for name, _, graph, rules, edits, protected, limits, _ in _repair_cases(profile, examples):
        for method in ("greedy", "branch_and_bound"):
            calls[name, method] = partial(repair_timeline, graph, rules, edits=edits, protected_events=protected,
                                          method=method, limits=limits,
                                          track_prefix_pruning=len(edits) <= 8 and method == "branch_and_bound")
    print(json.dumps(list(calls)), flush=True)
    for message in sys.stdin:
        name, method, repeats = json.loads(message)
        call = calls[name, method]
        start = perf_counter()
        for _ in range(repeats):
            call()
        print((perf_counter() - start) / repeats, flush=True)


def ask(process, scenario, algorithm, count):
    process.stdin.write(json.dumps([scenario, algorithm, count]) + "\n")
    process.stdin.flush()
    reply = process.stdout.readline()
    if not reply:
        raise RuntimeError(f"Timing worker exited unexpectedly: {process.args}")
    return float(reply)


def compare(before, after, output, repetitions, profile="full"):
    harness = Path(__file__).resolve().parents[1]
    with ExitStack() as stack:
        workers = []
        for source in (before.resolve(), after.resolve()):
            code = (harness if profile == "scaling" else source, source / "src")
            env = dict(os.environ, PYTHONHASHSEED="42", PYTHONPATH=os.pathsep.join(map(str, code)))
            process = stack.enter_context(subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()), "--worker", profile], cwd=source, env=env,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True))
            stack.callback(process.stdin.close)
            workers.append(process)
        cases_before, cases_after = [json.loads(process.stdout.readline()) for process in workers]
        if cases_before != cases_after:
            raise ValueError("Different timing workloads")
        with output.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(("scenario", "algorithm", "trial", "batch_calls", "seconds_before", "seconds_after"))
            for case_index, (scenario, algorithm) in enumerate(cases_before):
                # Warm both workers and choose the same batch size for both versions.
                warm = max(ask(process, scenario, algorithm, 1) for process in workers)
                batch = max(1, min(256, int(0.012 / warm)))
                for trial in range(1, repetitions + 1):
                    order = (0, 1) if (trial + case_index) % 2 else (1, 0)
                    timings = {index: ask(workers[index], scenario, algorithm, batch) for index in order}
                    writer.writerow((scenario, algorithm, trial, batch, timings[0], timings[1]))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        worker(*sys.argv[2:])
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("before", type=Path)
        parser.add_argument("after", type=Path)
        parser.add_argument("output", type=Path)
        parser.add_argument("--repetitions", type=int, default=9)
        parser.add_argument("--profile", choices=("full", "scaling"), default="full")
        args = parser.parse_args()
        if args.repetitions < 1:
            parser.error("--repetitions must be positive")
        compare(args.before, args.after, args.output, args.repetitions, args.profile)
