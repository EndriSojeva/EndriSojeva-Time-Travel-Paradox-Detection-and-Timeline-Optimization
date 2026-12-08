# Final optimization and evaluation

**English** · [Shqip](sq/vleresimi_final.md)

## Exact integer model

The optional SciPy/HiGHS backend serves catalogs consisting solely of independent
event removals. The current model accepts edgeless timelines without intervention
replay or custom rules and requests one optimal alternative. It uses bounded
integer fees so that the rounded binary assignment and integer objective can
be checked against the solver's certificate. Unsupported inputs and solver
outcomes fall back to Branch-and-Bound. The report identifies the backend in
`method_used`.

For each removable event i, introduce a binary xᵢ with cost cᵢ and minimize
Σ cᵢxᵢ. Two events stating incompatible values for the same entity, attribute
and timestamp give xᵢ + xⱼ ≥ 1. A contradiction inside a single event forces
that event's removal. Protected events are fixed at zero. Every feasible
set of removals covers the conflicts, and covering them makes the remaining
timeline consistent under the supported rules. The solver's result is replayed
through the project operations and validated before being returned.

In the [fourteen-conflict ring](../data/examples/conflict_ring_14.json),
seven disjoint conflicts require at least seven removals by themselves.
Removing alternating events covers all fourteen for cost 7. This provides
an independent optimum for verifying the result.

## Optional consistency policies

In the scenario editor or JSON, `cycle_policy=forbid` makes directed cycles
violations. The default `allow_consistent` policy evaluates the declared
causal and logical rules. `no_double_presence=true` checks that occurred
records for one entity at the same exact time declare a single location.
Records with unspecified locations supply no location evidence. New
rules are opt-in for compatibility with existing scenarios.

## Measured detection

The core detector reuses the initial event validation by scanning only
records with state assertions in its exclusive-state rule. On the
20,000-event profile, `get_event` calls decreased from 40,000 to 20,016.
At 200,000 events and 600,000 relations, the median full detection time
was **3.988 s** on the baseline and **2.931 s** on the updated engine
in three runs per version. Both correctly identified all planted cycles
and violations. Per-trip evidence was timed separately.

These timings use sequential source runs. The call counts show the
reduction in duplicate work. Runtime observations are specific to the
measured workloads and machine.

The independent million-event chain has **1,000,007 relations**. A single
untraced run of the updated engine took **13.342 s**, with a **1,536.57 MiB**
resident high-water mark. All eight planted violations and all eight cyclic
regions were identified, with zero false positives and misses. The chain
uses one forward link per step and eight planted backward links.
[Million-event run](../results/final/detection-million.json)

## Matched repair results

The six cases use identical per-case limits across the four methods.
The following medians are from three trials on the fourteen-conflict ring,
with 800 edit attempts, 20 seconds and one alternative.

| Method | Feasible cost | Certified lower bound | Edit attempts | Median time (ms) |
| --- | ---: | ---: | ---: | ---: |
| Greedy | 7 | — | 77 | 45.5 |
| Beam Search | 7 | — | 368 | 180.3 |
| Branch-and-Bound | — | 7 | 800 | 564.5 |
| ILP | 7 | 7 | 7 | 18.2 |

The data also records a zero-second case for each method and the
Branch-and-Bound fallback on overlapping trips with ordered interventions.

[Baseline measurements](../results/final/detection-baseline.json) ·
[Updated measurements](../results/final/detection-current.json) ·
[Four-method comparison](../results/final/repair.json)

## Reproduction

With the environment from the [README](../README.md), run from the
repository root. The outputs record the measured source SHA and dependency
versions. For a baseline rerun, load the `src` directory of commit
`e3fe5e93a7933b9eac5bcbee95e76d8790b05647` through `PYTHONPATH` and
provide that full commit with `--source-sha`.

```powershell
.\.venv\Scripts\python.exe -m experiments.final_evaluation detection --size 20000 --repetitions 1 --profile --output results/latest/profile.json
.\.venv\Scripts\python.exe -m experiments.final_evaluation detection --size 200000 --output results/latest/detection.json
.\.venv\Scripts\python.exe -m experiments.final_evaluation detection --size 1000000 --repetitions 1 --output results/latest/detection-million.json
.\.venv\Scripts\python.exe -m experiments.final_evaluation repair --output results/latest/repair.json
```

The detection times exclude graph generation. The repair experiment
records elapsed time, Python allocations and resident peak separately.
ILP attempts count replayed project edits. They do not represent internal
solver search nodes.
