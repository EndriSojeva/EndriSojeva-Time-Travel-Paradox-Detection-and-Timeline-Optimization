import json
from dataclasses import replace
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from timetravel.detection import detect_paradoxes
from timetravel.graph import get_event
from timetravel.repair import RepairEdit, SearchLimits, repair_timeline
from timetravel.scenarios import load_scenario, parse_scenario

ROOT = Path(__file__).resolve().parents[1]
CONFLICT = ROOT / "data" / "examples" / "contradictory_timeline.json"


@pytest.mark.parametrize("field, invalid", [
    ("required_events", "ab"), ("required_events", [1]), ("events", {}),
    ("relations", [None]), ("travel_actions", ["invalid"]), ("prerequisites", ["invalid"]),
    ("protected_events", ["missing"]), ("event_count", 3), ("schema_version", True),
])
def test_parser_reports_invalid_field(field, invalid):
    data = json.loads(CONFLICT.read_bytes())
    data[field] = invalid
    with pytest.raises(ValueError, match=field):
        parse_scenario(json.dumps(data))


@pytest.mark.parametrize("method", ["greedy", "branch_and_bound"])
def test_explored_limit_is_independent_of_edits_and_returned_count(method):
    scenario = load_scenario(CONFLICT)
    result = repair_timeline(scenario.graph, scenario.constraints, method=method,
                             limits=SearchLimits(100, 10, 3, 1))
    assert result.status == "limit_reached" and not result.optimality_proven
    assert result.limit_reason == "explored alternatives"
    assert result.metrics.alternatives_explored == 1
    assert result.metrics.candidates_explored == 2 and len(result.alternatives) == 1
    assert result.best.report.consistent


def test_reaching_same_timeline_in_two_orders_counts_once():
    scenario = load_scenario(CONFLICT)
    edits = (RepairEdit("prevent_travel", "trip-one"), RepairEdit("prevent_travel", "trip-two"))
    result = repair_timeline(scenario.graph, scenario.constraints, edits=edits, use_greedy_bound=False)
    assert result.status == "no_solution"
    assert result.metrics.candidates_explored == 4
    assert result.metrics.alternatives_explored == 3  # Both edit orders reach the same new timeline.


def test_returning_to_initial_timeline_does_not_spend_an_alternative():
    scenario = load_scenario(CONFLICT)
    event = get_event(scenario.graph, "report_a")
    edits = (RepairEdit("modify_event", event.id, replace(event, label="Relabeled")),
             RepairEdit("modify_event", event.id, event))
    result = repair_timeline(scenario.graph, scenario.constraints, edits=edits,
                             limits=SearchLimits(max_explored_alternatives=1), use_greedy_bound=False)
    assert result.status == "no_solution" and result.metrics.alternatives_explored == 1


@pytest.mark.parametrize("cap", [1, 100])
@pytest.mark.parametrize("attempts", [2, 5000])
def test_trace_preserves_search_and_contains_only_recorded_decisions(cap, attempts):
    scenario = load_scenario(ROOT / "data" / "examples" / "repair_tradeoff.json")
    options = dict(limits=SearchLimits(attempts, 10, 1), use_greedy_bound=False)
    plain = repair_timeline(scenario.graph, scenario.constraints, **options)
    traced = repair_timeline(scenario.graph, scenario.constraints, **options, trace_limit=cap)
    assert (plain.status, plain.limit_reason) == (traced.status, traced.limit_reason)
    assert replace(plain.metrics, elapsed_seconds=0) == replace(traced.metrics, elapsed_seconds=0)
    assert [alt.total_cost for alt in plain.alternatives] == [alt.total_cost for alt in traced.alternatives]
    if traced.best:
        assert traced.best.report == detect_paradoxes(traced.best.graph, scenario.constraints)
    trace = traced.trace
    nodes = {node.path: node for node in trace.nodes}
    assert nodes[()].lower_bound == 5
    assert len(nodes) <= cap
    assert all(path[:-1] in nodes for path in nodes if path)
    if cap == 1:
        assert trace.truncated
    elif attempts == 2:
        assert any(node.status == "limit" for node in nodes.values())
    else:
        assert traced.optimality_proven
        assert nodes[trace.best_path].lower_bound == traced.best.total_cost
        assert any(node.status == "pruned" for node in nodes.values())


def test_streamlit_uses_same_upload_across_graph_detection_and_repair():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=40).run()
    app.sidebar.radio[0].set_value("Graph Builder")
    app.file_uploader[0].set_value(("timeline.json", b"{broken", "application/json")).run()
    assert not app.exception and "Cannot load timeline" in app.error[0].value
    app.file_uploader[0].set_value(("timeline.json", CONFLICT.read_bytes(), "application/json")).run()
    assert not app.exception and app.json
    app.sidebar.radio[0].set_value("Paradox Detection").run()
    assert not app.exception and "Inconsistent" in app.error[0].value
    app.sidebar.radio[0].set_value("Timeline Repair").run()
    next(w for w in app.number_input if w.label == "Max alternatives explored").set_value(1)
    app.button[0].click().run()
    assert not app.exception and "minimum cost is proven" in app.info[0].value
    assert next(w for w in app.metric if w.label == "Certified lower bound").value == "1"
    assert next(w for w in app.metric if w.label == "Best feasible cost").value == "1"
    assert next(w for w in app.metric if w.label == "Alternatives explored").value == "1"
    assert next(w for w in app.metric if w.label == "Total repair cost").value == "1"
