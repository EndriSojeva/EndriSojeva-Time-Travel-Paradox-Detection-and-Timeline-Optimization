import json
from pathlib import Path

import matplotlib.pyplot as plt
import pytest
from streamlit.testing.v1 import AppTest

from timetravel.graph import build_graph
from timetravel.models import Event
from timetravel.operations import remove_event, reschedule_event
from timetravel.visualization import draw_timeline, layout_timeline

ROOT = Path(__file__).resolve().parents[1]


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
    figures = [draw_timeline(state, layout=layout) for state in (original, repaired)]
    try:
        assert figures[0].axes[0].get_xlim() == figures[1].axes[0].get_xlim()
        assert figures[0].axes[0].get_ylim() == figures[1].axes[0].get_ylim()
        if chronological:
            assert [label.get_text() for label in figures[1].axes[0].get_xticklabels()] == ["1919", "1970", "2020"]
    finally:
        for figure in figures:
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
