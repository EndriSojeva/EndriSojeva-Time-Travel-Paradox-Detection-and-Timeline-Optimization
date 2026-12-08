import json
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import pytest
from matplotlib.patches import FancyArrowPatch
from streamlit.testing.v1 import AppTest

from timetravel.graph import build_graph
from timetravel.algorithms.kosaraju import kosaraju_components
from timetravel.algorithms.tarjan import strongly_connected_components
from timetravel.models import CausalRelation, Event
from timetravel.operations import remove_event, reschedule_event, travel_to_past
from timetravel.visualization import draw_timeline, layout_timeline

ROOT = Path(__file__).resolve().parents[1]


def test_kosaraju_matches_networkx_and_tarjan_on_seeded_and_deep_graphs():
    graphs = [nx.gnp_random_graph(32, 0.08, seed=seed, directed=True) for seed in range(8)]
    deep = nx.path_graph(5000, create_using=nx.DiGraph)
    deep.add_edge(4999, 1)
    deep.add_edges_from([(0, 0), (5000, 5000)])
    for graph in [nx.DiGraph(), *graphs, deep]:
        expected = {frozenset(group) for group in nx.strongly_connected_components(graph)}
        assert {frozenset(group) for group in kosaraju_components(graph)} == expected
        assert {frozenset(group) for group in strongly_connected_components(graph)} == expected


def test_streamlit_live_comparison_and_performance_filters():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
    app.sidebar.radio[0].set_value("Algorithm Comparison").run()
    app.selectbox[0].set_value("grandfather_paradox.json").run()
    next(button for button in app.button if button.label == "Run traversal comparison").click().run()
    assert not app.exception
    comparison = app.dataframe[0].value
    assert comparison["Algorithm"].tolist() == ["DFS", "Tarjan", "Kosaraju"]
    assert comparison["Checks passed"].all()
    app.sidebar.radio[0].set_value("Performance Analysis").run()
    next(widget for widget in app.multiselect if widget.label == "Algorithms").set_value(["tarjan"])
    next(widget for widget in app.multiselect if widget.label == "Event counts").set_value([2000]).run()
    assert not app.exception
    filtered = app.dataframe[0].value
    assert len(filtered) and set(filtered["algorithm"]) == {"tarjan"} and set(filtered["events"]) == {2000}
    assert app.get("download_button")
    next(widget for widget in app.multiselect if widget.label == "Algorithms").set_value(["kosaraju"]).run()
    assert not app.exception
    kosaraju = app.dataframe[0].value
    assert set(kosaraju["algorithm"]) == {"kosaraju"}
    assert set(kosaraju["scenario"]) == set(filtered["scenario"])
    assert kosaraju["correct_trials"].eq(5).all()
    assert kosaraju[["runtime_ms", "peak_python_kib", "peak_resident_mib"]].notna().all().all()
    scaling = next(widget for widget in app.selectbox if widget.key == "scaling-algorithm")
    scaling.set_value("tarjan").run()
    assert not app.exception
    large = next(table.value for table in app.dataframe if "peak_python_mib" in table.value.columns
                 and "events" in table.value.columns)
    assert set(large.events) == {2000, 10_000, 50_000, 100_000}
    assert large.correct_trials.eq(3).all()
    next(widget for widget in app.selectbox if widget.key == "benchmark-suite").set_value("repair").run()
    size = next(widget for widget in app.multiselect if widget.key == "repair-performance-size")
    size.set_value([200]).run()
    assert not app.exception
    assert {row["Algorithm"] for row in app.dataframe[0].value.to_dict("records")} == {
        "Greedy", "Beam Search", "Branch and Bound", "ILP",
    }
    assert not any(item.value == "Four-method repair experiment" for item in app.subheader)


@pytest.mark.parametrize("chronological", [True, False])
def test_comparison_keeps_positions_of_unchanged_events(chronological):
    original = build_graph([Event("a", "Past", 1919), Event("b", "Same year", 1919),
                            Event("c", "Later", 2020)], [])
    repaired = reschedule_event(remove_event(original, "b").graph, "c", 1970).graph
    layout = layout_timeline(original, repaired, chronological=chronological)
    before, after = layout.for_graph(original), layout.for_graph(repaired)
    assert before["a"] == after["a"] and "b" not in after
    if chronological:
        assert layout.timestamps == (1919, 1970, 2020)
        assert before["a"][0] == before["b"][0] and before["a"][1] != before["b"][1]
        assert before["a"][0] < after["c"][0] < before["c"][0]
        assert before["c"][1] == after["c"][1]
    figures = [draw_timeline(original, layout=layout, removed_nodes=["b"]),
               draw_timeline(repaired, layout=layout)]
    try:
        assert figures[0].axes[0].get_xlim() == figures[1].axes[0].get_xlim()
        assert figures[0].axes[0].get_ylim() == figures[1].axes[0].get_ylim()
        assert figures[0].axes[0].get_position().bounds == figures[1].axes[0].get_position().bounds
        if chronological:
            assert [label.get_text() for label in figures[1].axes[0].get_xticklabels()] == ["1919", "1970", "2020"]
    finally:
        for figure in figures:
            plt.close(figure)


def test_selected_time_travel_stays_dashed_without_duplicating_the_arrow():
    original = build_graph([Event("a", "Past", 1900), Event("b", "Later", 2000)],
                           [CausalRelation("a", "b")])
    graph = travel_to_past(original, "trip", "b", "a").graph
    figure = draw_timeline(graph, evidence_edges=[("b", "a")], prerequisites=[("a", "b")])
    try:
        arrow_styles = [patch.get_linestyle() for patch in figure.axes[0].patches
                        if isinstance(patch, FancyArrowPatch)]
        assert len(arrow_styles) == 3
        assert (0, (5, 3)) in arrow_styles
        assert "dotted" in arrow_styles
    finally:
        plt.close(figure)


def test_streamlit_focus_filters_the_graph_and_details_then_restores_full_view():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=40).run()
    app.sidebar.radio[0].set_value("Paradox Detection").run()
    app.selectbox[0].set_value("grandfather_paradox.json").run()
    assert not app.exception and len(app.dataframe[0].value) == 4
    scope = next(widget for widget in app.radio if widget.label == "Graph scope")
    scope.set_value("Conflicts only").run()
    assert not app.exception and set(app.dataframe[0].value["ID"]) == {"e0", "e1", "e2"}
    assert app.get("image")
    assert not app.warning
    next(widget for widget in app.radio if widget.label == "Graph scope").set_value("Full graph").run()
    assert not app.exception and "intervention" in set(app.dataframe[0].value["ID"])


def test_large_upload_is_paged_and_small_repair_displays_trace():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45).run()
    graph = {"description": "Large test timeline",
             "events": [{"id": f"e{i}", "label": f"Event {i}", "time": i} for i in range(75)],
             "relations": [{"source": f"e{i}", "target": f"e{i + 1}"} for i in range(74)]}
    app.sidebar.radio[0].set_value("Graph Builder")
    app.file_uploader[0].set_value(("large.json", json.dumps(graph).encode(), "application/json")).run()
    assert not app.exception and len(app.dataframe[0].value) == 24
    app.number_input[0].set_value(4).run()
    assert list(app.dataframe[0].value["ID"]) == ["e72", "e73", "e74"]

    app.file_uploader[0].set_value(None)
    app.sidebar.radio[0].set_value("Timeline Repair").run()
    app.selectbox[0].set_value("repair_tradeoff.json").run()
    app.checkbox[0].set_value(True)
    app.button[0].click().run()
    assert not app.exception
    assert len(app.get("image")) == 3
    assert not app.warning
    trace = next(table.value for table in app.dataframe if "Lower bound" in table.value.columns)
    assert trace["Edit"].iloc[0] == "Original timeline"
    assert len(trace) <= 30


def test_selected_prerequisite_focus_and_intervention_comparison_continue_to_repair():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    app.sidebar.radio[0].set_value("Paradox Detection").run()
    app.selectbox[0].set_value("intervention_repair.json").run()
    next(widget for widget in app.selectbox if widget.label == "Focus on a violation").set_value(1).run()
    assert set(app.dataframe[0].value["ID"]) == {"ancestor", "arrival", "departure"}
    assert any("Declared prerequisite: ancestor → departure" in caption.value for caption in app.caption)
    assert any("sets ancestor to prevented" in item.value for item in app.markdown)
    next(widget for widget in app.checkbox if widget.label.startswith("Compare before")).set_value(True).run()
    assert not app.exception and len(app.get("image")) == 2
    assert any("Consistent · 0 violations" in caption.value for caption in app.caption)
    assert any("New violations after effects" in caption.value for caption in app.caption)
    next(button for button in app.button if button.label == "Open Timeline Repair").click().run()
    assert app.sidebar.radio[0].value == "Timeline Repair"
    assert app.selectbox[0].value == "intervention_repair.json"


def test_streamlit_focuses_each_overlapping_trip_in_albanian():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    app.sidebar.selectbox[0].set_value("sq")
    app.sidebar.radio[0].set_value("Paradox Detection").run()
    app.selectbox[0].set_value("overlapping_trips.json").run()
    focus = next(item for item in app.selectbox if item.label == "Fokusohu te një udhëtim")
    focus.set_value(0).run()
    assert not app.exception and len(app.get("image")) == 2
    assert any("departure_a → arrival_a → archive → departure_a" in item.value for item in app.markdown)
    assert any("nga ndërhyrja · 1, 2" in item.value for item in app.caption)
    next(item for item in app.selectbox if item.label == "Fokusohu te një udhëtim").set_value(1).run()
    assert not app.exception and len(app.get("image")) == 2
    assert any("departure_b → arrival_b → archive → departure_b" in item.value for item in app.markdown)
