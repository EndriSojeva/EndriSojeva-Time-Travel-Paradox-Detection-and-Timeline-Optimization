# Extended scaling experiment

**English** · [Shqip](sq/scaling_results.md)

The baseline engine is `5851ae7e8e67feb2f495cabab8b16542685d7456`.
The improved engine is `a21aa5842408ea05df3676b671fdc985c8d2b2e9`.
The benchmark harness is `7cc369b1cba692911290ad890e2e6fb7ca94736a`.
Both engines use the same workloads, one machine, the same dependency versions,
and three trials per case. The environment manifests record the exact sources
and versions. [Baseline environment](../results/scaling/baseline/environment.json) ·
[Improved environment](../results/scaling/current/environment.json)

## Workloads and validation

- **Detection.** Sparse graphs of 2,000 to 100,000 events have forward links of
  spans 1, 2 and 5, plus eight planted backward links and eight independent
  state conflicts per graph. DFS witnesses are checked for validity. Tarjan
  partitions are checked against NetworkX. The full detector is checked against
  the planted violation identities and the structural reference. The optional
  per-trip evidence view is outside this timing workload.
- **Repair.** Two fixtures and three conflict rings use the same catalog,
  maximum of 800 edit attempts, 20-second search limit and one requested
  alternative in both versions. In an even ring, each event has two neighboring
  conflicts. A set of disjoint adjacent pairs requires at least half of the
  events to be removed. Removing alternating events attains that minimum.
  The harness also checks catalogs with up to six edits against exhaustive
  search. Greedy and Branch-and-Bound appear in the raw data.
- **Resources.** Runtime excludes graph generation. A separate traced replay
  measures peak Python allocations, and an isolated worker measures resident
  process peak including startup and input. The reported comparison of
  runtimes uses a second pass with warmed workers and three alternating timing
  pairs. The block runs provide the memory and search counters.

## Measured results

Each engine passed 36 detection checks. The full detector matched 96 planted
violations over its repeated trials, with zero false positives and misses.
The times are paired medians. Memory columns describe the improved engine.

| Events | Relations | Baseline (ms) | Improved (ms) | Python peak (MiB) | Resident peak (MiB) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2,000 | 6,000 | 26.44 | 27.49 | 0.44 | 40.89 |
| 10,000 | 30,000 | 146.03 | 140.09 | 2.43 | 56.29 |
| 50,000 | 150,000 | 719.62 | 778.19 | 13.84 | 144.46 |
| 100,000 | 300,000 | 1,724.99 | 1,754.20 | 27.63 | 253.70 |

Detection times vary across sizes and runs. The clearest improvement is in the
measured search work for repair.

| Repair workload | Baseline attempts | Improved attempts | Improved outcome |
| --- | ---: | ---: | --- |
| Cost trade-off | 40 | 23 | Minimum 5 proven in 3 of 3 runs. |
| Overlapping trips | 8 | 8 | Minimum 2 proven in 3 of 3 runs. |
| Ring of 6 conflicts | 162 | 76 | Minimum 3 proven in 3 of 3 runs. |
| Ring of 10 conflicts | 800 | 602 | Minimum 5 proven in 3 of 3 runs. The baseline found no feasible repair within the budget. |
| Ring of 14 conflicts | 800 | 800 | The improved search certified a lower bound of 7, without finding a feasible repair within the budget. |

## Reproduction on Windows

Run from the project root with the project's virtual environment. The example
uses the current harness and two archived copies of the measured package.

```powershell
$engines = [ordered]@{
    baseline = '5851ae7e8e67feb2f495cabab8b16542685d7456'
    current = 'a21aa5842408ea05df3676b671fdc985c8d2b2e9'
}
$scratch = Join-Path ([System.IO.Path]::GetTempPath()) ('timeline-scaling-' + [guid]::NewGuid().ToString('N'))
$previousPythonPath = $env:PYTHONPATH
$previousHashSeed = $env:PYTHONHASHSEED
try {
    $env:PYTHONHASHSEED = '42'
    foreach ($engine in $engines.GetEnumerator()) {
        $snapshot = Join-Path $scratch $engine.Key
        New-Item -ItemType Directory -Path $snapshot -Force | Out-Null
        $archive = Join-Path $snapshot 'source.tar'
        git archive --format=tar --output $archive $engine.Value src
        tar -xf $archive -C $snapshot
        $env:PYTHONPATH = Join-Path $snapshot 'src'
        .\.venv\Scripts\python.exe -m experiments.benchmark --profile scaling --repetitions 3 --process-memory --source-sha $engine.Value --output "results/scaling-local/$($engine.Key)"
    }
} finally {
    $env:PYTHONPATH = $previousPythonPath
    $env:PYTHONHASHSEED = $previousHashSeed
}
.\.venv\Scripts\python.exe -m experiments.paired_timing (Join-Path $scratch 'baseline') (Join-Path $scratch 'current') results/scaling-local/paired_timing.csv --profile scaling --repetitions 3
```

[Baseline CSV](../results/scaling/baseline/raw.csv) · [Improved CSV](../results/scaling/current/raw.csv) ·
[Improved summaries](../results/scaling/current/summary.csv) · [Paired times](../results/scaling/paired_timing.csv)
