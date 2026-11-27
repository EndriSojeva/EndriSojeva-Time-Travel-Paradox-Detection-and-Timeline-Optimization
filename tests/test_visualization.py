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
    next(widget for widget in app.radio if widget.label == "Graph scope").set_value("Full graph").run()
    assert not app.exception and "intervention" in set(app.dataframe[0].value["ID"])
