# Complexity analysis

**English** · [Shqip](sq/complexity_analysis.md)

Let V be event count and E be causal edge count. Graph storage and construction
use O(V + E) space and expected time, assuming constant-time identifier hashing.

DFS visits each vertex and inspects each outgoing edge at most once. The active
path index gives the witness start in constant expected time. Constructing a
witness takes O(V) in the worst case. Iterative Tarjan visits each vertex and
edge once and pushes and pops each vertex once. Each algorithm runs in O(V + E)
time and uses O(V) auxiliary space beyond the input graph. The SCC partition and
cycle witnesses also require O(V) output space. Finding one witness per cyclic
SCC preserves the bound because components are disjoint and DFS only expands
vertices in the current component. Edges leaving a component are inspected at
most once in this pass. Enumerating all simple cycles may require exponential output.

The optional per-trip view runs one shortest-path search per cyclic trip
when preparing the display or JSON evidence. For *T* such trips this adds
up to *O(T(V + E))* path-search time, plus indexing and emitting the linked
violations. The core detector and repair search keep their original traversal
bounds.

Let S be the number of stated entity effects, A the number of recorded trips,
and R the number of explicit prerequisites and required IDs. Validation and the
built-in rules take expected O(V + E + S + A + R) time, assuming constant-time
hashing and bounded text field sizes. Variable-length event metadata and report
text add time proportional to their size. The assertion index requires O(S)
space, status and structural working data require O(V), and violations can add
O(E + S + A + R) output space. Custom rules can have different bounds.

## Repair search

Let *M* be the number of distinct catalog entries, *K* the result limit, and
*D ≤ M* the maximum edit depth reached. Greedy makes at most *M(M+1)/2*
attempts. Branch-and-Bound may visit up to *P(M) = Σ(d=0..M) M!/(M−d)!*
ordered prefixes before pruning, memoization or resource limits. Each valid
transition copies a graph, constructs a timeline key and validates constraints.
With declared interventions, a transition also restores the saved baseline
and reapplies active effects in order. Its extra time is linear in the
number and payload size of the effect and baseline records. Graph copies
carry both sets of records. The search key includes the baseline for affected
events, since equivalent visible states can diverge when a trip is withdrawn.
Built-in rules allow rejected candidates to skip SCC and witness construction.
An insertion or removal of a heap entry costs *O(log F)* rank comparisons for
frontier size *F*. The cost bound is reused between updates to the retained
solutions, which can scan up to *K* ranks. Equal-cost prefixes remain eligible
so that ties and multiple alternatives can be resolved. Greedy provides a
feasible upper bound when it finds a solution. It offers no global optimum
guarantee.

Use the following peak sizes over the run. Count storage for graph and rule
payloads as well as the containers holding them.

| Symbol | Storage represented |
| --- | --- |
| *G* | One graph plus its metadata and copy workspace, including NetworkX adjacency maps, event state assertions, recorded trips, and inherited history. For histories with at most *J* entries and *W* total record payload (including cascaded edge records), this is *O(V + E + S + A + J + W)* for standard graph data. |
| *Q* | One key, with event, relation and trip entries and event assertion payload. For built-in data it is bounded by *O(V + E + S + A)*. Custom-rule identities also hold an ordered path of length at most *D*. |
| *B* | One detection report, at most *O(V + E + S + A + R)* plus variable-length text for built-in rules. An inconsistent built-in candidate retains just the constraint violations. |
| *L* | One remaining-edit bitmask in machine words, *O(1 + M / w)* for word width *w*. |
| *U* | Distinct evaluated identities, plus the original. Their keys live for the whole search. Greedy's visited set also references at most *D+1* of them. |
| *N* | Exact-search memo entries for timeline key, remaining mask and (for custom rules) path. Each stores a best rank, which also references an ordered path. |
| *F* | Peak live heap entries, including entries left stale by dominance updates. |

A live state is bounded by *H = O(G + Q + B + D + L)*, with *D* covering
the path and edit-reference tuple. A rank holds an exact fractional cost.
The formulas treat scalar costs and IDs as bounded-size values. For arbitrary
precision, include the maximum numerator/denominator size in each state and
memo rank and account for it in rank comparisons.

- **Greedy** keeps a constant number of graph-bearing states, including the
  original, current, best trial and incumbent. Space is
  *O(M + H + U(Q + D))* as a uniform bound. Drop *D* from the identity term
  for built-in rules.
- **Branch-and-Bound** uses
  *O(M + (F + K + 1)H + U(Q + D) + N(Q + D + L))* space. This upper
  bound allows keys to be charged under both a live state and an index.
  Memo and deduplication tables retain keys and ranks even after their graph
  copies are released. There is no persistent report cache.
  Optional diagnostics add *O(T(D + A_label))* space for *T* recorded
  decisions and maximum edit label length *A_label*. The trace stores paths,
  text and bounds, with a cap of 100 records and no graph copies.
- **Output and limits**. Returning results copies up to *K* graphs for
  independent use. At most one candidate is built per attempted edit.
  The attempt cap therefore bounds *F*, *U* and *N* by the number of
  attempts plus one. The explored-alternative cap also bounds *U*.
  Without caps, *F*, *U* and *N* can grow as large as *P(M)* in the
  worst-case bound. A wall-clock cap is checked between search decisions,
  so a single costly transition can overrun it. Custom constraints can
  add their own time and space overhead.

In the recorded experiment,
increasing forward-edge probability at a fixed 2,000 vertices increased the
observed traversal time. Changes in DFS runtime also depend on how early a
witness is found. The independent oracle is capped at six edits, and exact raw
prefix accounting at eight. The five-conflict configuration reached its candidate
limit. These finite measurements do not establish asymptotic behavior.
