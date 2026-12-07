"""Portable JSON evidence for a scenario analysis and its repair run."""

import json
from dataclasses import asdict


def _detection(report):
    return {
        "consistent": report.consistent,
        "cycles": [list(cycle.event_ids) for cycle in report.cycles],
        "violations": [asdict(violation) for violation in report.violations],
    }


def scenario_report(scenario, detection, detection_metrics, *, repair=None, configuration=None, measurement=None):
    """Save the original input, evidence, exact costs and settings used for repair."""
    graph = scenario.graph
    data = {
        "report_version": 1,
        "scenario": scenario.data,
        "events_analyzed": len(graph),
        "relations_analyzed": graph.number_of_edges(),
        "detection": _detection(detection) | {"measurement": asdict(detection_metrics)},
    }
    if repair is not None:
        lower, upper = repair.cost_lower_bound, repair.cost_upper_bound
        data["repair"] = {
            "configuration": configuration,
            "status": repair.status,
            "limit_reason": repair.limit_reason,
            "optimality_proven": repair.optimality_proven,
            "minimum_cost_proven": repair.minimum_cost_proven,
            "minimum_cost": str(upper) if repair.minimum_cost_proven else None,
            "cost_lower_bound": str(lower) if lower is not None else None,
            "cost_upper_bound": str(upper) if upper is not None else None,
            "measurement": asdict(measurement),
            "counters": asdict(repair.metrics) | {
                "exact_prefix_discard_share_pct": repair.metrics.exact_prefix_discard_share_pct,
                "raw_prefix_space_pruned_pct": repair.metrics.raw_prefix_space_pruned_pct,
            },
            "alternatives": [
                {"id": item.id, "cost": str(item.total_cost), "validation": _detection(item.report),
                 "changed_events": item.changed_events, "changed_relations": item.changed_relations,
                 "edits": [asdict(edit) for edit in item.edits]}
                for item in repair.alternatives
            ],
        }
    return json.dumps(data, ensure_ascii=False, indent=2)
