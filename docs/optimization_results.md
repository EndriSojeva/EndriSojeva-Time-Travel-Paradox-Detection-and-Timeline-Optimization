# Optimization experiment

**English** · [Shqip](sq/optimization_results.md)

The full-profile experiment uses five trials for each workload and algorithm.
Each pair uses the same scenario, seeds, edit catalog, search limits and Windows
Python environment. Separate replays supply the traced Python and resident
process peaks. Sequential runtime varied substantially even for unchanged
traversals, so the optimization comparison uses nine untraced timing pairs
per configuration. Each version runs in a warmed worker, with order alternated
within each configuration and the same batch size for both.

The baseline is `a25252e38a9c19f27a1479d15e04218a85f9f109`, with the resident
memory benchmark harness from `4fcc239` overlaid for measurement. The optimized
source is `b1f49b39549608be8ff446b0999535f1acbfd26a`. Both runs use the same
harness. The trace is disabled during timing.

The optimization skips SCC and cycle-witness construction in inconsistent
built-in repair candidates. A feasible candidate still receives complete
evidence. Built-in checks are validated as before, and custom rule calls follow
the full detection path. Event field names are computed once. Branch-and-Bound
reuses the current upper bound until the retained alternatives change.

Standalone DFS and Tarjan retain their iterative linear-time traversals.
The seeded generator continues to consume random draws in its original order.
Timeline edits continue to make independent graph copies, including their audit
history. There is no persistent cache of graphs or reports.

To reproduce, run the harness against the two source versions in separate
copies on the same machine. Use `--profile full --repetitions 5 --process-memory`
and `PYTHONHASHSEED=42` for both. When overlaying the harness on the baseline,
record the baseline commit as the package source SHA. Compare the resulting
run directories with this command from the project root.

```powershell
.\.venv\Scripts\python.exe -m experiments.paired_timing path/to/baseline path/to/optimized results/paired.csv
.\.venv\Scripts\python.exe -m experiments.compare_runs results/before results/after results/comparison --timing results/paired.csv
```

The comparison joins individual trials by configuration and trial number,
verifies the input and settings, and checks correctness, repair cost, search
status and decision counters. It calculates changes between medians within
each configuration. The comparison figure summarizes these changes with a
second median across configurations. Case-level results remain the basis for
interpreting the effect of input size and limits.

## Measured results

| Algorithm and workload | Before | After | Runtime reduction | Correctness check |
| --- | ---: | ---: | ---: | --- |
| DFS, median across workloads | — | — | 1.03% | Same witnesses and structural checks across the full profile |
| Tarjan, median across workloads | — | — | −0.09% | Same SCC partition against NetworkX |
| Detector, 2,000 events, p = 0.025, seed 42 | 120.340 ms | 112.988 ms | 6.11% | Same declared and structural outcomes |
| Greedy, trade-off fixture | 3.025 ms | 2.635 ms | 12.88% | Cost 6; heuristic result |
| Branch-and-Bound, trade-off fixture | 10.284 ms | 9.762 ms | 5.08% | Cost 5; oracle and exact proof agree |
| Branch-and-Bound, five conflicts | 398.024 ms | 355.088 ms | 10.79% | Cost 27; 1,000 attempts; optimum unproven |

Across configurations, the median runtime reductions were 15.00% for detection,
12.93% for Greedy and 10.70% for Branch-and-Bound. DFS and Tarjan were unchanged
in code and serve as a reference for measurement variability. The traced Python
allocation peak decreased by a median of 0.52% for Greedy and 1.18% for
Branch-and-Bound. Resident memory changes were small across methods, with
median changes below 0.4% in absolute value. Those samples show interpreter and
input costs and provide no evidence of a material resident peak reduction.

All 84 configurations matched on recorded outcomes and decision counters.
Each version passed all 300 detection checks. In the trade-off fixture the
exact method made 40 edit attempts and admitted 21 distinct timelines, with
8 exact expansions, 11 bound cuts and 3 dominance cuts. The five-conflict
configuration admitted 380 distinct timelines before reaching its budget.
These bounds apply to the measured catalogs and limits.

See the [raw baseline](../results/reference/baseline_raw.csv), [optimized trials](../results/reference/raw.csv),
[paired timings](../results/reference/paired_timing.csv), [comparison CSV](../results/reference/comparison.csv)
and [comparison figure](../results/reference/figures/optimization_comparison.png).
