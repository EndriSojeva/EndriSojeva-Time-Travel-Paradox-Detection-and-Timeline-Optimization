# Methodology

**English** · [Shqip](sq/methodology.md)

Author: Endri Sojeva. Deadline: December 1, 2026.

## Timeline model

`Event` is an immutable record keyed by a unique nonblank ID. `time` is a finite
numeric year or timestamp on a common scale. The optional location, affected
entities, state assertions, importance, edit cost and status carry context.
A `StateChange` asserts an affected entity's attribute and value after an event.
Status is `planned`, `occurred` or `prevented`. It is stored as evidence for future
rules. It does not change causal links on its own. Importance and edit costs are
finite and nonnegative. Importance is descriptive and does not determine edit cost.

`build_graph` stores events as nodes and dependencies as directed edges. An edge
points from cause to effect. `causal` edges may be simultaneous or forward in time.
`time_travel` edges require an earlier target. When legacy input omits the kind,
the builder infers it from the endpoint times. Existing edge kinds are preserved
on rescheduling, and a time change that violates a kind is rejected. Each ordered
pair can have one edge. Parallel dependencies, calendars and propagation of state
assertions are outside this model.

## Operations and costs

### Ordered interventions and repair catalogs

A scenario's optional `interventions` array describes effects of named
`travel_actions`. Each object identifies a `travel_action_id` and an `event_id`,
then sets a `status`, a replacement array of `state_changes`, or both. The
destination event of the trip is its arrival. An intervention may affect
events at or after that arrival. The engine applies the effects in array
order and checks the resulting facts against the original dependencies and
prerequisites. Effects remain explicit inputs to the model.

The graph retains the original record of each affected event. Withdrawal
of a trip by cancellation, prevention or removal of its edge restores that
baseline and reapplies the remaining active effects. For example, in
[`intervention_repair.json`](../data/examples/intervention_repair.json),
an intervention prevents the ancestor's survival while the descendant's
birth and departure are still recorded. The solver identifies both the
causal edge and the declared prerequisite. Preventing the trip costs 2
and restores the ancestor. Cancelling it costs 3. Edits to affected events
update their baseline before the active effects are projected.

An optional `repair_edits` array replaces the automatic edit catalog.
Each entry contains a `kind`, `target` and optional `cost`.
`reschedule_event` uses a numeric `value` for the new time.
`modify_event` and `modify_relation` accept a complete replacement object
as their `value`. Relation targets use a two-ID array. An omitted catalog
selects the automatic options; an empty array permits zero proposed edits.
An omitted cost uses the model's default fee. Explicit fees are finite and
nonnegative, so cumulative cost remains a valid lower bound.

### Copy-on-write operations

All operations in `timetravel.operations` take a graph from `build_graph`. A valid
operation returns `OperationResult(graph, record)` with a deep copy and its cost.
A rejected operation raises `ValueError` and leaves the input unchanged. Graphs
returned by the API can be used for independent branches. Each edit appends an
immutable record to `graph.graph['timeline_history']`, including before and after
values where applicable and the relations removed by a cascade. This is an audit
trail for the branch. Direct changes to NetworkX dictionaries bypass the model.

| Operation and inputs | Validation and effect | Charged cost |
| --- | --- | --- |
| `add_event(event)` | Requires an unused ID. Adds the node. | New event cost |
| `modify_event(event)` | Requires its ID to exist. Replaces modeled fields and revalidates incident edges. | Previous event cost |
| `reschedule_event(id, time)` | Requires an existing ID, a finite time and valid incident edges. Changes the time only. | Previous event cost |
| `remove_event(id)` | Requires an existing ID. Removes the node and its edges, cancelling associated named trips. | Previous event cost, inclusive of the cascade |
| `add_relation(relation)` | Requires existing endpoints, a valid kind for their times and an unused directed pair. | New relation cost |
| `modify_relation(relation, previous_endpoints=...)` | Requires an existing edge. Updates its cost, kind or endpoints. Omitted kind preserves the old kind. A named trip must retain a backward edge. | Previous relation cost |
| `remove_relation(source, target)` | Requires an existing edge. Removes it and cancels any associated named trip. | Previous relation cost |
| `travel_to_past(action_id, source, target, cost=1)` | Requires an unused action ID, existing departure and arrival, an earlier arrival and an unused pair. Adds a named backward edge. | Supplied cost, also stored on the new edge |
| `cancel_travel(action_id, cost=1)` | Requires an active named trip. Removes its edge and records cancellation. | Supplied cost |
| `prevent_travel(action_id, cost=1)` | Requires an unused action ID. Reserves it as prevented without creating an edge. | Supplied cost |

Action IDs are scoped to a branch and cannot be reused after cancellation or
prevention. Travel links existing events. Cancellation removes the travel link
without reversing other edits or deleting its endpoints. Prevention reserves a
named action. It does not forbid all possible links between the same endpoints.
Unnamed backward edges can be removed with `remove_relation`.

```python
from timetravel.graph import build_graph
from timetravel.models import Event
from timetravel.operations import cancel_travel, travel_to_past

original = build_graph([Event("arrival", "Arrival", 1840),
                        Event("departure", "Departure", 1920)], [])
trip = travel_to_past(original, "trip-1", "departure", "arrival", cost=2)
alternative = cancel_travel(trip.graph, "trip-1")
assert trip.graph.has_edge("departure", "arrival")
assert not alternative.graph.has_edge("departure", "arrival")
```

`TimelineConstraint` defines the rule interface. A `ConstraintViolation`
can carry a causal or logical classification, responsible event IDs and directed
relation evidence. The example files illustrate results under the declared rules.

Run the focused tests with `python -m pytest tests/test_graph.py tests/test_constraints.py`
or the full suite with `python -m pytest` from the configured environment.

## Detection and consistency
Iterative DFS tracks the active path and returns its closed suffix when an edge
leads to an active vertex. Iterative Tarjan tracks discovery indices, low-link
values and a stack of unassigned vertices to identify SCCs. A component is cyclic
if it contains multiple vertices or a self-loop. The report returns one DFS
witness per cyclic component, including directed edges. Traversal follows graph
insertion order, so repeated analysis of the same ordered input gives the same
output. Reordering equivalent input may change witnesses or presentation order.

A timeline is consistent when its evaluated rules return no violations. A cycle
or backward edge is structural evidence. Apply these rules independently:

- **Exclusive state.** Occurred events may assert only one distinct value for
  each `(time, entity, attribute)` key. Different times and events that have yet
  to occur do not produce competing assertions for that key.
- **Causal prerequisite.** Every declared incoming edge of an occurred event
  requires an occurred source. A planned or prevented source is reported with
  its effect and the responsible edge.
- **Active travel.** A named active trip requires two occurred endpoints and
  its recorded edge. Prevented and cancelled trips do not assert an active trip.
- **Explicit prerequisites and required events.** A JSON `prerequisites` item
  declares `event_id` and `required_event_id`. If the dependent occurred, its
  prerequisite must exist and have occurred, even when an edit removed the edge
  or prerequisite node. `required_events` is a list of IDs whose occurrence is
  mandatory without a dependent. A recorded status of `planned` is insufficient
  for these rules. These are scenario declarations, not inferred physics.

For the fictional grandfather paradox, the traveler interferes before the family
is founded. The scenario encodes the negative outcome as `e0` (ancestor survival)
being prevented. `e1` (birth) still claims occurrence and depends on `e0` by edge.
`e2` (departure) also explicitly requires `e0`. The report identifies the loop,
the failed causal dependency and the failed existence prerequisite. The loop
with revision A at both dates is consistent. The two incompatible beacon
assertions at the same year produce a contradiction in an acyclic graph.

```python
from pathlib import Path
from timetravel.detection import detect_paradoxes
from timetravel.scenarios import load_scenario

scenario = load_scenario(Path("data/examples/grandfather_paradox.json"))
report = detect_paradoxes(scenario.graph, scenario.constraints)
assert len(report.cycles) == 1 and not report.consistent
```

The report keeps SCCs and witnesses separate from rule violations and provides
event IDs, rule IDs, explanations and relevant edges for candidate repair.
Passing `[]` as the rules requests structural analysis only. The model does
not propagate world state between timestamps or infer unrecorded occurrences.
Default rules are read-only. Extension rules are expected to follow that contract.
Tests compare SCCs with NetworkX on 18 seeded graphs and check a 2,500-node chain
and cycle without recursion. Notebook 02 produces a table and graphs for the
four structural and logical outcomes. These are correctness demonstrations.

The per-trip view and JSON export can also show named active trips and unnamed
backward edges individually. For a trip in a cyclic component, a shortest
directed return path completes a witness containing that specific trip.
The one-based violation numbers refer to the report's violation order.
Route links identify violations with evidence on the travel edge or its witness.
Intervention links identify violations involving a declared target of the trip.
These associations describe the recorded evidence. Overlapping trips can
share a component, a witness segment or a violation.

## Minimum-cost repair

The input is a finite catalog of `RepairEdit` values. Each entry can be used once
per plan. A successful plan ends at its first consistent timeline under the same
rules as the original. The default catalog is generated once from the original
events and edges: remove a non-protected event, remove an edge, or cancel its
named trip. Explicit entries can also replace event fields, set a finite time,
rewire or modify an edge, or prevent an unused trip ID. Only supplied values
are searched. The search does not invent events, timestamps or dependencies.
Changing, rescheduling or deleting a protected event is rejected. Editing an
incident relation is allowed. Deletion cascades through its edges and cancels
named trips, while the detector still enforces explicit existence prerequisites.

For a feasible plan of edits \(e_1, \ldots, e_d\), with successive graphs \(G_i\),
minimize \(C = \sum_{i=1}^d c(e_i, G_{i-1})\). Every fee is nonnegative. Event and
edge replacements, removals and reschedules charge the previous record's fee in
the current graph. Named cancellation defaults to the current edge fee and can
be given an explicit fee. Prevention defaults to one. Search sums exact rational
representations of the input decimal fees. This avoids rounding at ties.

Greedy accepts a strict reduction in the count of active violations. It favors
free improving edits, then larger reduction per cost, larger reduction, lower
cost and catalog order. It keeps the cheapest feasible result it examined and
can stop locally even when a nonimproving intermediate edit would enable a fix.

Branch-and-Bound expands feasible ordered prefixes by their cost lower bound.
Nonnegative fees make the current cost a lower bound. With built-in rules
and without intervention replay, each exclusive-state conflict requires at least
one direct edit to an event in that conflict. The cheapest first-edit fee in
the catalog bounds the cost of resolving that conflict. The search adds these costs for
conflicts with disjoint event sets, so one edit is charged at most once. A capped
Greedy preview can supply an incumbent. When K distinct solutions have been
found, a branch is pruned only if its lower bound strictly exceeds the worst
retained cost. Ties are explored. Results rank by cost, number of edits, then
catalog index sequence. Equivalent modeled states with the same remaining
edits are dominated by the best such prefix. For custom constraints, which may
inspect history, the search keeps distinct prefixes. Alternatives have
independent graphs and distinct modeled states. They include a final consistency
report, audit records and the final diff of events and edges.

If the search exhausts the frontier or eliminates it with valid bounds, the
minimum is proven within this finite model. Exhaustion without a feasible
candidate proves there is no solution in the catalog. At a resource limit,
the smallest bound among the pending prefixes (including a partially expanded
parent) and the incumbent cost is a certified lower bound. The best feasible
cost, when available, is the upper bound for the minimum. When the bounds
coincide, the minimum cost is proven even if the search has yet to rank all
requested alternatives. The JSON report records both bounds as exact rational
strings. Already consistent input returns a zero-cost copy, even when the graph
has a cycle.

`candidates_explored` counts attempted edits, including rejected edits and Greedy
preview attempts. `expanded` counts inconsistent states entered for expansion.
`pruned` counts bound or dominance discards, model no-ops and Greedy discards that
do not improve or revisit a state. `invalid` records rejected operations separately.
`greedy_candidates` reports the preview or heuristic portion of candidate attempts.
The search-time limit is cooperative between edits. A single copy or consistency
check may finish after the deadline. The edit-attempt budget counts attempts,
including rejected edits. The explored-alternative budget counts each new
timeline admitted for consistency evaluation, excluding the original and
built-in no-ops. The same timeline counts once across Greedy and exact search
for built-in rules. Extension rules can depend on history, so distinct edit
paths count separately for them. The return limit caps only the retained plans.

### Reading the search tree

The tree shows decisions recorded by Branch-and-Bound, starting at the original
timeline. Each edge applies one catalog edit. The node's lower bound includes
the accumulated cost and any applicable conflict costs. The tree's upper bound
is the worst retained feasible cost
after the decision, when the requested number of alternatives is available.
An empty upper bound indicates fewer feasible alternatives than requested. A valid Greedy
preview can seed that bound and is reported separately. Each node is numbered
and linked to its edit, status, bounds and reason in the details table.

Pruned prefixes retain the recorded reason. Queued nodes can remain in the
trace after a resource limit. A highlighted best solution was retained from a
recorded exact-search prefix. If the best result came from the Greedy preview
or after the trace filled, the app reports that fact in the caption. The 30-node
display cap and the overall search limit are independent. Full-search counters
and the result status remain authoritative for the proof.

Notebook 03 demonstrates the trade-off fixture (Greedy cost 6, exact cost 5),
an already consistent cycle (cost 0), an infeasible protected case and a
candidate-limited run. The numeric results describe the supplied fixtures.

## Experimental evaluation

Streamlit also measures the currently loaded scenario. It runs detection
or repair in a fresh process and reports elapsed time for the first call
without tracing. On Windows and Linux the same worker reports its lifetime
resident peak before tracing starts. A separate replay measures peak
Python allocations under the same search limits. Instrumentation may
change how many states that replay reaches before a time limit. When the
worker is unavailable, the application still runs the analysis and marks
the memory metrics as unavailable.

The full profile tests DAGs with 10, 100, 500 and 2,000 events. Each size uses
forward-edge probabilities 0.005 and 0.025 with seeds 42 and 73. The runner stores
realized directed edge density separately. Additional families plant disjoint
named travel loops and same-time conflicts or sample random backward edges.
Planted violations are matched by rule, involved event IDs and directed relation
evidence. The grandfather fixture adds both causal and logical ground truth.
The CSV distinguishes matching, false positive and missed violations. NetworkX's
SCC partition serves as a separate structural check. For random backward
edges, the structural answer comes from NetworkX instead of a planted count.
The repair fixtures include the grandfather paradox, a consistent loop, competing
repair costs, protected infeasibility and both time and candidate limits. The
repair sweep holds graph size at 10 and varies one to five state conflicts;
its move catalog contains only the conflicting events' removals. More conflicts
also increase catalog size, so the effects cannot be separated by this sweep.

Both methods in each pair see the same graph, rules, limits and candidate catalog.
DFS seeks one witness and Tarjan returns a partition. Their timings compare work
on the same input, while their outputs have different purposes. The reference run
uses five timed trials per configuration with alternating algorithm order. Each row
pairs `perf_counter` timing with a separate `tracemalloc` replay. The traced peak
covers Python allocations made during the call. Existing graph memory, untracked
native allocations and process resident memory are outside that measurement.
With `--process-memory`, a fresh worker deserializes the input and replays the
same workload without tracing. `peak_resident_bytes` records its high-water mark
from Windows PeakWorkingSetSize or Linux `/proc/self/status` VmHWM, converted to
bytes. It includes interpreter startup, imports, input and resident allocations.
Its value is specific to the worker, and it cannot be interpreted as incremental
algorithm memory. Unsupported platforms or unavailable counters leave the value
blank. The replay's
status and candidate count are recorded because tracing may change a time-limited
outcome. The time-limit sentinel uses zero seconds to check the limit path
reliably. A real run at a positive deadline depends on machine and workload.
Windows results record the clean measured source SHA and library versions.

`raw.csv` contains individual trials and `summary.csv` contains counts, ranges,
quartiles and medians per configuration. Repair costs are blank when no valid
incumbent was returned. Exact decimal cost strings are also stored in raw data.
The independent oracle exhausts the ordered feasible-prefix tree for catalogs
with at most six entries. It stops at invalid transitions or first consistency,
as specified by the model. This can prove costs for these individual instances.

### What the two pruning shares measure

- A **candidate** is an attempted edit, including invalid and Greedy preview
  attempts. An **expansion** enters an inconsistent prefix's edit loop. An
  exact **bound cut** rejects a prefix whose cumulative cost exceeds the retained
  threshold. Consistent terminal options discarded by cost are counted
  separately in `terminal_discarded`. A **dominance cut** rejects an equivalent state with the same
  remaining edits and a no-better prefix rank. The `pruned` counter also includes
  no-op and heuristic discards. Invalid edits have their own counter.
- **Exact prefix discard share** is `(bound cuts + dominance cuts) / (bound cuts
  + dominance cuts + exact expansions)`. The denominator counts these exact
  decisions and excludes Greedy preview, terminal solutions and invalid edits.
- **Raw prefix space pruned** is `skipped descendants / Σ P(M,d)` for `d=1..M`,
  reported only for catalogs of at most eight edits. For each cut nonterminal
  prefix with `k` remaining choices, its strictly deeper subtree has
  `Σ P(k,d)` raw descendants. The cut prefixes are disjoint. The denominator is
  the exact unfiltered universe, which includes invalid and post-consistency
  prefixes. Skips caused directly by invalid edits, terminal consistency, or
  search limits contribute zero. For capped runs this is the share accounted
  for by observed cuts only. A blank share denotes an undefined denominator or
  unmeasured quantity.

### Reference run and interpretation

The [reference run](../results/reference/environment.json) records the source
and environment. Use the [summary CSV](../results/reference/summary.csv) for
measured performance and the [raw CSV](../results/reference/raw.csv) for
individual trials. In the trade-off fixture, Greedy returns cost 6 and exact
search proves cost 5, which the exhaustive oracle confirms. Status and limit
fields distinguish proven optima from feasible results found before interruption.
The recorded Windows timings and allocation measurements describe these specific
workloads and do not establish asymptotic behavior.
