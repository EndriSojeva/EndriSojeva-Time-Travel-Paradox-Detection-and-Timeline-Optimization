import json
import sys
from pathlib import Path
from types import ModuleType

import pytest
import scenario_editor
from streamlit.testing.v1 import AppTest

from timetravel.detection import detect_paradoxes
from timetravel.graph import get_event
from timetravel.measurement import WorkloadMetrics
from timetravel.operations import TravelStatus, cancel_travel, reschedule_event
from timetravel.repair import SearchLimits, repair_timeline
from timetravel.reporting import scenario_report
from timetravel.scenarios import load_scenario, parse_scenario


EXAMPLE = Path(__file__).resolve().parents[1] / "data" / "examples" / "intervention_repair.json"
APP = EXAMPLE.parents[2] / "app.py"


def test_intervention_changes_existing_history_and_cheapest_repair_withdraws_it():
    data = json.loads(EXAMPLE.read_bytes())
    original = parse_scenario(json.dumps({**data, "interventions": []}))
    assert detect_paradoxes(original.graph, original.constraints).consistent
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


def test_uploaded_intervention_reports_evidence_cost_and_run_metrics():
    app = AppTest.from_file(str(APP), default_timeout=80).run()
    app.sidebar.radio[0].set_value("Paradox Detection")
    app.file_uploader[0].set_value(("intervention.json", EXAMPLE.read_bytes(), "application/json")).run()
    assert not app.exception and "Inconsistent" in app.error[0].value
    assert any("ancestor → departure" in caption.value for caption in app.caption)
    assert next(metric.value for metric in app.metric if metric.label == "Detection time").endswith(" ms")
    assert next(metric.value for metric in app.metric if metric.label == "Detection Python peak").endswith(" KiB")

    app.sidebar.radio[0].set_value("Timeline Repair").run()
    app.button[0].click().run()
    assert not app.exception
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Total repair cost"] == "2"
    assert metrics["Repair time"].endswith(" ms")
    assert metrics["Repair Python peak"].endswith(" KiB")
    if sys.platform.startswith(("linux", "win32")):
        assert metrics["Repair resident peak"].endswith(" MiB")
    assert metrics["Exact decisions pruned"].endswith("%")
    assert metrics["Raw prefix space pruned"].endswith("%")
    assert any("Withdrawn" in list(table.value["Status"]) for table in app.dataframe
               if "Trip" in table.value.columns)


def test_editor_catalog_remains_active_across_pages():
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    app.sidebar.radio[0].set_value("Graph Builder").run()
    app.selectbox[0].set_value("intervention_repair.json").run()
    next(button for button in app.button if button.label == "Edit a copy of this scenario").click().run()
    next(widget for widget in app.selectbox if widget.label == "Edit collection").set_value("Repair options").run()
    next(widget for widget in app.selectbox if widget.label == "Record").set_value(0).run()
    next(widget for widget in app.number_input if widget.label == "Repair fee").set_value(1.5)
    next(button for button in app.button if button.label == "Save record").click().run()
    next(button for button in app.button if button.label == "Use this scenario").click().run()
    app.sidebar.radio[0].set_value("Timeline Repair").run()
    next(button for button in app.button if button.label == "Find repairs").click().run()
    assert not app.exception
    assert next(metric.value for metric in app.metric if metric.label == "Total repair cost") == "3/2"
    assert app.get("download_button")


def test_report_preserves_input_proof_and_exact_cost():
    scenario = load_scenario(EXAMPLE)
    repair = repair_timeline(scenario.graph, scenario.constraints, edits=scenario.repair_edits,
                             limits=SearchLimits(max_alternatives=2), track_prefix_pruning=True)
    metrics = WorkloadMetrics(0.001, 256, 1024)
    report = json.loads(scenario_report(scenario, repair.initial_report, metrics,
                                       repair=repair, configuration={"method": "branch_and_bound"}, measurement=metrics))
    assert parse_scenario(json.dumps(report["scenario"])).repair_edits == scenario.repair_edits
    assert report["detection"]["violations"][1]["prerequisite"] == ["ancestor", "departure"]
    assert report["repair"]["minimum_cost"] == "2"
    assert report["repair"]["minimum_cost_proven"]
    assert report["repair"]["cost_lower_bound"] == report["repair"]["cost_upper_bound"] == "2"
    assert report["repair"]["alternatives"][0]["edits"][0]["operation"] == "prevent_travel"


def test_one_joint_repair_beats_cutting_both_dependencies_in_overlapping_trips():
    scenario = load_scenario(EXAMPLE.with_name("overlapping_trips.json"))
    joint = repair_timeline(scenario.graph, scenario.constraints, edits=scenario.repair_edits,
                            limits=SearchLimits(max_alternatives=1))
    separate = repair_timeline(scenario.graph, scenario.constraints, edits=scenario.repair_edits[2:],
                               limits=SearchLimits(max_alternatives=1))
    assert joint.optimality_proven and joint.best.total_cost == 2
    assert len(joint.best.edits) == 1 and joint.best.edits[0].operation == "prevent_travel"
    assert separate.optimality_proven and separate.best.total_cost == 6 and len(separate.best.edits) == 2
    metrics = WorkloadMetrics(0.001, 256, 1024)
    payload = json.loads(scenario_report(scenario, joint.initial_report, metrics, repair=joint, measurement=metrics))
    original = payload["detection"]["travel_evidence"]
    assert [item["action_id"] for item in original] == ["trip_a", "trip_b"]
    assert original[0]["intervention_violations"] == [1, 2]
    remaining, = payload["repair"]["alternatives"][0]["validation"]["travel_evidence"]
    assert remaining["action_id"] == "trip_b" and remaining["cycle"] is not None


def test_dashboard_demo_navigation_and_results_are_scenario_specific():
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    app.file_uploader[0].set_value(("intervention.json", EXAMPLE.read_bytes(), "application/json")).run()
    next(button for button in app.button if button.label == "Repair active scenario").click().run()
    next(button for button in app.button if button.label == "Find repairs").click().run()
    app.sidebar.radio[0].set_value("Dashboard").run()
    assert not app.exception
    assert any("intervention.json" in heading.value for heading in app.subheader)
    assert next(metric.value for metric in app.metric if metric.label == "Best repair cost") == "2"
    assert len(app.get("download_button")) == 2
    next(button for button in app.button if button.label == "Consistent Loop").click().run()
    assert app.sidebar.radio[0].value == "Paradox Detection"
    assert app.selectbox[0].value == "consistent_loop.json"
    app.sidebar.radio[0].set_value("Dashboard").run()
    assert not app.exception
    assert not any(metric.label == "Best repair cost" for metric in app.metric)
    assert len(app.get("download_button")) == 1
    next(button for button in app.button if button.label == "Create a scenario").click().run()
    assert app.sidebar.radio[0].value == "Graph Builder"
    assert any(widget.value == "Untitled scenario" for widget in app.text_input)


def test_dashboard_can_open_with_cached_editor_without_draft_factory(monkeypatch):
    cached = ModuleType("scenario_editor")
    cached.show_editor = scenario_editor.show_editor
    monkeypatch.setitem(sys.modules, "scenario_editor", cached)
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not app.exception
    next(button for button in app.button if button.label == "Create a scenario").click().run()
    assert not app.exception
    assert any(widget.value == "Untitled scenario" for widget in app.text_input)


def test_language_switch_keeps_the_active_scenario_and_repair():
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    app.sidebar.radio[0].set_value("Paradox Detection").run()
    app.selectbox(key="example-widget").set_value("intervention_repair.json").run()
    app.sidebar.selectbox(key="ui-language").set_value("sq").run()
    assert not app.exception and app.title[0].value == "Zbulimi i paradokseve"
    assert "Jokonsistente" in app.error[0].value
    assert any("Një udhëtim ndryshon mbijetesën" in item.value for item in app.markdown)
    assert any("Shkaku i saj i deklaruar" in item.value for item in app.markdown)
    assert "Paraardhësi mbijeton" in set(app.dataframe[0].value["Ngjarja"])
    assert app.selectbox(key="example-widget").value == "intervention_repair.json"
    next(button for button in app.button if button.label == "Hap riparimin e vijës kohore").click().run()
    next(button for button in app.button if button.label == "Gjej riparimet").click().run()
    assert not app.exception
    assert next(metric.value for metric in app.metric if metric.label == "Kostoja totale e riparimit") == "2"
    app.sidebar.selectbox(key="ui-language").set_value("en").run()
    assert not app.exception and app.title[0].value == "Timeline Repair"
    assert next(metric.value for metric in app.metric if metric.label == "Total repair cost") == "2"
    assert any("its declared cause" in item.value for item in app.markdown)


def test_repair_compares_three_algorithms_for_the_active_scenario():
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    app.sidebar.radio[0].set_value("Timeline Repair").run()
    app.selectbox[0].set_value("repair_tradeoff.json").run()
    next(widget for widget in app.number_input if widget.label == "Max alternatives returned").set_value(1)
    next(button for button in app.button if button.label == "Compare all three algorithms").click().run()
    assert not app.exception
    results = next(item.value.set_index("Algorithm") for item in app.dataframe if "Algorithm" in item.value.columns)
    assert results["Cost"].to_dict() == {"Branch and Bound": "5", "Greedy": "6", "Beam Search": "5"}
    assert results["Minimum proven"].to_dict() == {"Branch and Bound": True, "Greedy": False, "Beam Search": False}
