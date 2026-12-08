# Time Travel Paradox Detection and Timeline Optimization

**English** · [Shqip](README.sq.md) · [Raporti teknik](docs/sq/raporti.md)

Academic Python project by Endri Sojeva. The project models events and causal
relations as a directed graph, with cycle witnesses and rule-based consistency
validation and finite minimum-cost timeline repair.

The project includes a graph model, validated timeline edits, ten illustrative
scenarios, five notebooks and a Streamlit interface. A causal cycle alone does
not establish a logical paradox. Choose **Paradox Detection** in Streamlit to
inspect cycle witnesses and conflicts. Choose **Timeline Repair** to compare
Greedy with Branch-and-Bound, control search limits and inspect alternatives.
Global optimum claims are relative to the finite edit catalog. The comparison
and performance pages display the recorded reference run.
See [methodology](docs/methodology.md) and the
[time and space complexity analysis](docs/complexity_analysis.md).

Open [`overlapping_trips.json`](data/examples/overlapping_trips.json) and use
**Evidence by trip** to see two distinct paths in the same cyclic component.
The exact repair prevents one trip for 2 units and resolves both violations.

## Local setup on Windows

From the project root with Python 3.13 x64 available in PowerShell. The
constraints file records the versions used for the Windows submission check:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c constraints-win-py313.txt -e '.[dev,ilp]'
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the local address shown by Streamlit. In VS Code, select the `.venv`
interpreter and install the recommended Python, Pylance and Jupyter extensions.
Other Python versions supported by `pyproject.toml` can use the same install
command without the Windows constraints file.

The sidebar's **Gjuha / Language** selector switches between English and
Albanian. The active scenario and results stay in place. Built-in examples,
constraint explanations, controls and result tables are localized for display.
JSON fields, user-entered text and published benchmark files retain their
original language and format.

Use **Custom timeline (JSON)** in the sidebar to load a scenario across Graph
Builder, Paradox Detection and Timeline Repair. Start from a file under
`data/examples/`. `events` and `relations` must be arrays, and optional
`event_count` must match the number of event records. Use an array of IDs for
`required_events`, for example `["e0"]`. Timeline Repair exposes separate budgets
for edit attempts, distinct alternatives explored and alternatives returned.

**Timeline Repair** offers Greedy, Branch-and-Bound, Beam Search and optional ILP.
Use `pip install -e '.[dev,ilp]'` to install its SciPy/HiGHS backend.
Open [the fourteen-conflict ring](data/examples/conflict_ring_14.json) to run
**Compare all four algorithms** with the same limits. The ILP model covers
independent integer-cost event removals and returns one optimum. Streamlit
reports the solver used when an unsupported catalog falls back to Branch-and-Bound.
Beam Search retains a configurable number of candidate states per edit depth,
prioritizing fewer violations and lower accumulated cost. Its answer is
heuristic. Use **Compare all three algorithms** to compare results and measured
resources for the same scenario, catalog, protections, and limits.

The **Dashboard** shows the active scenario, offers shortcuts to analysis and
repair, and opens reference demonstrations. It also displays results and
downloadable reports from the current scenario when those runs are available.

In **Algorithm Comparison**, run DFS, Tarjan and iterative Kosaraju on the
same scenario. The three-run medians report elapsed time and memory. Both SCC
algorithms are checked against NetworkX, while DFS is checked for cycle
presence and a valid witness. Use **Performance Analysis** to filter and
download the published benchmark by workload, algorithm and event count.
The published reference and live measurements are displayed separately.

In **Graph Builder**, use **New scenario** or **Edit a copy of this scenario**
to open the editor. Save events, relations, trips, interventions and repair
options as records. Enable **Use a custom repair catalog** in scenario settings
to enter priced options. **Use this scenario** validates the draft and makes it
the active input in Graph Builder, Paradox Detection and Timeline Repair.
Download the scenario JSON to reuse it in another session. Use the sidebar
import control to load an existing file.

Detection and repair offer downloadable JSON reports. A repair report includes
the original input, selected algorithm, catalog, limits, measured resources,
constraint evidence, alternatives, exact costs and proof status.

Load `intervention_repair.json` to see a trip block an ancestor's survival.
The detector reports both the graph edge and the declared prerequisite.
In **Paradox Detection**, select a violation to focus its graph evidence.
The dotted arrow marks a declared prerequisite. Enable the comparison to
see the same timeline before and after the listed intervention effects.
**Open Timeline Repair** keeps the active scenario.
In Timeline Repair, the supplied catalog lets Branch-and-Bound prove that
preventing the trip for 2 units is cheaper than cancelling it for 3.
Custom JSON scenarios can declare ordered `interventions` and a priced
`repair_edits` catalog. See the [scenario fields and examples](docs/methodology.md#ordered-interventions-and-repair-catalogs).

The detection and repair pages display wall time and two memory metrics for
the current input. Repair also reports exact decision pruning and, for small
catalogs, the share of raw ordered prefixes skipped. An interrupted search
reports the metrics observed up to the limit.

The default graph lays out distinct timestamps from left to right with equal
spacing, and stacks events that share a timestamp. Switch to **Causal structure**
to group by graph connectivity or **Conflicts only** to show implicated events.
Dashed arrows indicate time travel, thick edges mark a cycle witness, and red
outlines identify conflict events. Original and repaired graphs share a layout
so unchanged events keep their positions when you compare them. Squares identify
protected events, diamonds mark the endpoints of edits, and crosses mark removed
events in the original panel. Large timelines use pages of up to 24 events and
100 links per panel. Detection and repair still use the entire input.

Enable **Record a search tree** in Timeline Repair for a small Branch-and-Bound
example. The numbered nodes refer to the decisions in the table below the tree.
Use the [academic demo guide](docs/demo_guide.md) to walk through the project.

## Notebooks and Kaggle

Use the project's Python environment for notebooks under `notebooks/`. Notebook
01 demonstrates timeline operations. Notebook 02 explains DFS and Tarjan and
compares consistent and inconsistent scenarios. Notebook 03 demonstrates Greedy,
exact, infeasible and limited repair runs. Notebooks 04 and 05 generate comparison
and scaling tables and figures. The [Kaggle notebooks](https://www.kaggle.com/endrisojeva)
use private snapshots pinned to GitHub commits. The runtime log identifies
the exact source snapshot. Record the full commit, dependency versions and
seeds for comparisons.

## Reproduce the benchmarks

```powershell
.\.venv\Scripts\python.exe -m experiments.generate_scenarios --size 40 --conflicts 6 --trips 8 --seed 73 --output results/generated.json
.\.venv\Scripts\python.exe -m experiments.benchmark --profile full --repetitions 5 --process-memory --output results/latest
```

Run from the repository root. Profiles `comparison` and `smoke` use smaller
workloads. The measured [reference run](results/reference/) supplies raw trials,
summary statistics, provenance and figures. Unpublished reruns stay ignored by
Git. See the [methodology](docs/methodology.md#experimental-evaluation) for
sampling, oracle checks, pruning formulas and memory limits. See the
[optimization comparison](docs/optimization_results.md) for matched before and
after runs.

The [extended scaling experiment](docs/scaling_results.md) compares pinned
engines on sparse graphs of up to 100,000 events and intertwined repairs.
See the [final evaluation](docs/final_evaluation.md) for the four-solver
comparison, optional consistency policies and the larger sparse workloads.

## Layout

`src/timetravel/` contains the timeline model, copy-on-write operations, cycle
and rule detection, Greedy and exact repair, and visualization. The Streamlit
app and notebooks consume the same package.
`data/examples/` contains synthetic inputs. `tests/` covers graph operations,
consistency rules, structural algorithms, optimization and the benchmark.
`experiments/` contains the scenario generator and benchmark runner.

See the [project checklist](docs/github_tasks.md) for the planned work and acceptance checks.
