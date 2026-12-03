import json
from pathlib import Path

import pytest

from timetravel.detection import detect_paradoxes
from timetravel.graph import get_event
from timetravel.operations import TravelStatus, cancel_travel, reschedule_event
from timetravel.repair import SearchLimits, repair_timeline
from timetravel.scenarios import load_scenario, parse_scenario


EXAMPLE = Path(__file__).resolve().parents[1] / "data" / "examples" / "intervention_repair.json"


def test_intervention_changes_existing_history_and_cheapest_repair_withdraws_it():
    scenario = load_scenario(EXAMPLE)
    report = detect_paradoxes(scenario.graph, scenario.constraints)
    assert not report.consistent
    assert get_event(scenario.graph, "ancestor").status == "prevented"
    assert {item.rule for item in report.violations} == {"causal_prerequisite", "event_precondition"}
    assert report.violations[1].prerequisite == ("ancestor", "departure")
    result = repair_timeline(scenario.graph, scenario.constraints, edits=scenario.repair_edits,
                             limits=SearchLimits(max_alternatives=2))
    assert result.optimality_proven
    assert [option.total_cost for option in result.alternatives] == [2, 3]
    assert all(option.report.consistent for option in result.alternatives)
    assert result.best.graph.graph["travel_actions"]["trip"].status == TravelStatus.PREVENTED
    assert get_event(result.best.graph, "ancestor").status == "occurred"
    assert get_event(scenario.graph, "ancestor").status == "prevented"


def test_interventions_replay_in_order_and_rescheduling_preserves_original_status():
    data = json.loads(EXAMPLE.read_bytes())
    data["events"].append({"id": "other_arrival", "label": "Second arrival", "time": 1918})
    data["event_count"] += 1
    data["travel_actions"].append(["second", "departure", "other_arrival"])
    data["interventions"].append({"travel_action_id": "second", "event_id": "ancestor", "status": "planned"})
    scenario = parse_scenario(json.dumps(data))
    assert get_event(scenario.graph, "ancestor").status == "planned"
    moved = reschedule_event(scenario.graph, "ancestor", 1921).graph
    first_only = cancel_travel(moved, "second").graph
    assert get_event(first_only, "ancestor").status == "prevented"
    baseline = cancel_travel(first_only, "trip").graph
    assert get_event(baseline, "ancestor").status == "occurred"
    assert get_event(baseline, "ancestor").time == 1921


@pytest.mark.parametrize("update, message", [
    ({"travel_action_id": "missing"}, "requires an active trip"),
    ({"event_id": "missing"}, "unknown event"),
    ({"event_id": "arrival", "state_changes": [{"entity": "unknown", "attribute": "power", "value": "off"}]},
     "affected entity"),
    ({"status": "invalid"}, "interventions"),
])
def test_invalid_intervention_is_reported(update, message):
    data = json.loads(EXAMPLE.read_bytes())
    data["interventions"][0].update(update)
    with pytest.raises(ValueError, match=message):
        parse_scenario(json.dumps(data))


def test_json_catalog_can_price_delay_below_removal():
    data = {
        "description": "Two reports conflict at the same time",
        "events": [
            {"id": "on", "label": "On", "time": 1, "entities": ["beacon"],
             "state_changes": [{"entity": "beacon", "attribute": "power", "value": "on"}]},
            {"id": "off", "label": "Off", "time": 1, "entities": ["beacon"],
             "state_changes": [{"entity": "beacon", "attribute": "power", "value": "off"}]},
        ],
        "relations": [],
        "repair_edits": [
            {"kind": "remove_event", "target": "off", "cost": 4},
            {"kind": "reschedule_event", "target": "off", "value": 2, "cost": 0.5},
        ],
    }
    scenario = parse_scenario(json.dumps(data))
    result = repair_timeline(scenario.graph, scenario.constraints, edits=scenario.repair_edits)
    evidence, = result.initial_report.violations
    assert evidence.state_conflict.values == ("on", "off")
    assert result.optimality_proven and str(result.best.total_cost) == "1/2"
    assert len(result.best.graph) == 2
    assert result.best.edits[0].cost == result.best.graph.graph["timeline_history"][-1].cost == 0.5
