# Academic demonstration

**English** · [Shqip](sq/demo_guide.md)

Use the [local setup](../README.md#local-setup-on-windows) and start Streamlit
from the repository root. Keep the [reference figures](../results/reference/figures/)
and [repair notebook](../notebooks/03_Timeline_Repair.ipynb) available for the
discussion.

| Segment | Demonstrate | Evidence |
| --- | --- | --- |
| Timeline model | In Graph Builder, load `consistent_loop.json`. Explain the direction of causal links and identify the dashed backward travel. | Chronological layout and event details. |
| Detection | In Paradox Detection, compare the consistent loop with `grandfather_paradox.json`. Identify the cycle witness and the rule and event IDs for each contradiction. | DFS witness, Tarjan components and recorded rule violations. |
| Overlapping trips | Open [`overlapping_trips.json`](../data/examples/overlapping_trips.json). In **Evidence by trip**, select each trip in turn. Then run Branch-and-Bound. | Distinct cycle witnesses in one component and one edit of cost 2 that resolves both violations. Restricting the catalog to cutting the two affected dependencies gives cost 6. |
| Optimization | In Timeline Repair, load `repair_tradeoff.json`. Compare Greedy and Branch-and-Bound with one returned alternative. | Greedy costs 6 units. Exact search proves a 5-unit repair within the finite catalog. |
| Search tree | Enable **Record a search tree** and run the exact search. Explain the lower bound, the feasible upper bound and an actual pruning decision from the table. | Recorded exact-search nodes and overview counters. |
| Limits | Allow one attempted edit and two returned alternatives on `contradictory_timeline.json`, then protect both reports and restore the budget. | Equal cost bounds prove the minimum before the alternative search finishes. The protected catalog has no repair. |
| Evaluation | Open Algorithm Comparison and Performance Analysis. Explain the timing spread and the two memory measurements. | Published CSVs, environment metadata and independent checks on small catalogs. |
| Reproduction | Show the GitHub release commit and the notebook source snapshot. Explain the choice of seeds, limits and repetitions. | Versioned source, tests and [methodology](methodology.md). |

An exact-search proof covers the supplied rules, edit catalog and cost model.
The experiment with a capped candidate budget illustrates why an interruption
requires a separate result status. Use the published source, figures and tested
notebooks as the technical materials for the handoff.
