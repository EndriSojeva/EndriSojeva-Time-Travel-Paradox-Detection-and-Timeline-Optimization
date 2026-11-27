"""Streamlit shell for the academic timeline analysis project."""

import json
from hashlib import sha256
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from timetravel.detection import detect_paradoxes
from timetravel.repair import RepairStatus, SearchLimits, repair_timeline
from timetravel.scenarios import load_scenario, parse_scenario
from timetravel.visualization import conflict_subgraph, draw_timeline, layout_timeline


def show_graph(graph, report=None, *, layout):
    problems = {event for item in report.violations for event in item.event_ids} if report else set()
    cycle_edges = {relation for cycle in report.cycles for relation in cycle.relations} if report else set()
    figure = draw_timeline(graph, problem_nodes=problems, cycle_edges=cycle_edges, layout=layout)
    st.pyplot(figure, bbox_inches=None)
    plt.close(figure)


def graph_scope(graph, report, *others):
    states = (graph, *others)
    if not report.violations:
        return states
    problems = {event for item in report.violations for event in item.event_ids}
    evidence = {edge for item in report.violations for edge in item.relations}
    focused = tuple(conflict_subgraph(state, problems, evidence) for state in states)
    if not any(focused):
        return states
    scope = st.radio("Graph scope", ["Full graph", "Conflicts only"], horizontal=True,
                     index=int(len(graph) > 24 or graph.number_of_edges() > 100))
    if scope == "Conflicts only":
        st.caption("Shows events named in the original conflicts and the relations between them.")
        return focused
    return states


def show_event_details(graph):
    if not graph:
        return
    with st.expander(f"Event details ({len(graph)})"):
        st.dataframe([{"ID": node, "Event": data["label"], "Time": str(data["time"]),
                       "Location": data.get("location"), "Status": data.get("status")}
                      for node, data in sorted(graph.nodes(data=True), key=lambda item: (item[1]["time"], item[0]))],
                     hide_index=True)


def show_repair(scenario, filename, chronological):
    graph = scenario.graph
    report = detect_paradoxes(graph, scenario.constraints)
    st.subheader("Original timeline")
    if report.violations:
        for item in report.violations:
            st.write(f"**{item.rule}** · {item.explanation}")
    else:
        st.success("The original timeline is consistent under the selected rules.")

    with st.form("repair_options"):
        method = st.selectbox("Algorithm", ["Branch and Bound", "Greedy"])
        protected = st.multiselect("Protected events", list(graph), default=scenario.data.get("protected_events", []))
        first, second, third, fourth = st.columns(4)
        candidates = first.number_input("Max edit attempts", min_value=0, max_value=50_000, value=5_000)
        seconds = second.number_input("Max search seconds", min_value=0.0, max_value=60.0, value=5.0)
        alternatives = third.number_input("Max alternatives returned", min_value=1, max_value=10, value=3)
        explored = fourth.number_input("Max alternatives explored", min_value=0, max_value=50_000, value=5_000)
        submitted = st.form_submit_button("Find repairs")
    if submitted:
        result = repair_timeline(
            graph, scenario.constraints, protected_events=protected,
            method="greedy" if method == "Greedy" else "branch_and_bound",
            limits=SearchLimits(candidates, seconds, alternatives, explored),
        )
        st.session_state["repair-result"] = (filename, result)
    stored_file, stored_result = st.session_state.get("repair-result", (None, None))
    result = stored_result if stored_file == filename else None
    labels = {
        RepairStatus.ALREADY_CONSISTENT: "Already consistent at zero cost",
        RepairStatus.HEURISTIC: "Valid Greedy repair. Global optimality is unproven.",
        RepairStatus.OPTIMAL: "Minimum repair cost proven for the current edit catalog",
        RepairStatus.NO_IMPROVEMENT: "Greedy found no valid repair along its descent",
        RepairStatus.NO_SOLUTION: "No valid repair exists in the current edit catalog",
    }
    if result is not None:
        if result.status == RepairStatus.LIMIT_REACHED:
            st.info(f"Search stopped at the {result.limit_reason} limit. Optimality is unproven.")
        else:
            st.info(labels[result.status])
        metrics = result.metrics
        columns = st.columns(4)
        columns[0].metric("Edit attempts", metrics.candidates_explored)
        columns[1].metric("Alternatives explored", metrics.alternatives_explored)
        columns[2].metric("States expanded", metrics.expanded)
        columns[3].metric("Pruned", metrics.pruned)
    if result is None or result.best is None:
        shown, = graph_scope(graph, report)
        show_graph(shown, report, layout=layout_timeline(shown, chronological=chronological))
        show_event_details(shown)
        return

    choices = {alt.id: alt for alt in result.alternatives}
    selected = st.selectbox("Repair alternative", list(choices), disabled=len(choices) == 1)
    alternative = choices[selected]
    st.metric("Total repair cost", str(alternative.total_cost))
    st.caption(f"Changed events: {', '.join(alternative.changed_events) or 'none'}")
    changed = ", ".join(f"{a} → {b}" for a, b in alternative.changed_relations)
    st.caption(f"Changed relations: {changed or 'none'}")
    if alternative.edits:
        st.table([{"Operation": edit.operation, "Cost": edit.cost,
                   "Target": getattr(edit.before or edit.after, "id", None)
                   or f"{edit.before.source} → {edit.before.target}"}
                  for edit in alternative.edits])
    before, after = graph_scope(graph, report, alternative.graph)
    shared_layout = layout_timeline(before, after, chronological=chronological)
    left, right = st.columns(2)
    with left:
        st.markdown("**Original**")
        show_graph(before, report, layout=shared_layout)
        show_event_details(before)
    with right:
        st.markdown("**Repaired · consistent**")
        show_graph(after, alternative.report, layout=shared_layout)
        show_event_details(after)


def show_benchmarks(section):
    reference = Path(__file__).parent / "results" / "reference"
    if not (reference / "summary.csv").is_file():
        st.info("Run the benchmark to generate the reference tables and figures.")
        return
    environment = json.loads((reference / "environment.json").read_text(encoding="utf-8"))
    data = pd.read_csv(reference / "summary.csv")
    data["runtime_ms"] = data["runtime_seconds_median"] * 1_000
    data["peak_python_kib"] = data["peak_python_bytes_median"] / 1024
    st.caption(f"Source {environment['source_sha'][:12]} · Python {environment['python']} · "
               f"{environment['repetitions']} trials per configuration")
    if section == "Algorithm Comparison":
        traversal = data[data["algorithm"].isin(["dfs", "tarjan"])]
        st.caption("DFS finds one cycle witness. Tarjan returns the full SCC partition.")
        st.dataframe(traversal[["scenario", "algorithm", "events", "relations", "runtime_ms", "peak_python_kib"]],
                     hide_index=True)
        columns = ["scenario", "algorithm", "cost_median", "proven_trials", "candidates_explored_median",
                   "runtime_ms", "peak_python_kib", "statuses"]
        if "alternatives_explored_median" in data:
            columns.insert(5, "alternatives_explored_median")
        st.dataframe(data[data["suite"] == "repair"][columns], hide_index=True)
        st.image(str(reference / "figures" / "repair_costs.png"))
        st.caption("A missing cost indicates that no feasible result was returned. A capped search does not prove optimality.")
    else:
        st.image(str(reference / "figures" / "detection_scaling.png"))
        st.image(str(reference / "figures" / "repair_search.png"))
        columns = ["scenario", "algorithm", "events", "relations", "correct_trials", "runtime_ms", "peak_python_kib"]
        columns.extend(name for name in ("correctly_detected_paradoxes_median", "false_positive_paradoxes_median",
                                         "missed_paradoxes_median") if name in data)
        st.dataframe(data[data["suite"] == "detection"][columns], hide_index=True)
        st.caption("Memory shows peak Python allocations tracked by tracemalloc, in KiB. It is not process RAM.")


st.set_page_config(page_title="Time Travel Lab", page_icon="⏳", layout="wide")
st.sidebar.title("Time Travel Lab")
section = st.sidebar.radio("Workspace", ["Dashboard", "Graph Builder", "Paradox Detection",
                                        "Timeline Repair", "Algorithm Comparison", "Performance Analysis"])
upload = st.sidebar.file_uploader("Custom timeline (JSON)", type=["json"])
st.title(section)
st.caption("Endri Sojeva · Time Travel Paradox Detection and Timeline Optimization")
if section == "Dashboard":
    st.info("Build a causal graph, check its consistency and compare repair strategies.")
    st.markdown("Explore directed causal graphs in **Graph Builder**. A causal cycle alone does not establish a logical paradox.")
elif section in ("Graph Builder", "Paradox Detection", "Timeline Repair"):
    examples = Path(__file__).parent / "data" / "examples"
    try:
        if upload is None:
            selected = st.selectbox("Illustrative scenario", sorted(p.name for p in examples.glob("*.json")))
            scenario = load_scenario(examples / selected)
        else:
            content = upload.getvalue()
            selected = "upload:" + sha256(content).hexdigest()
            scenario = parse_scenario(content)
            st.caption(f"Uploaded timeline: {upload.name}")
    except (ValueError, OSError, RecursionError) as error:
        st.error(f"Cannot load timeline: {error}")
        st.stop()
    graph = scenario.graph
    st.write(scenario.description)
    st.caption(f"{graph.number_of_nodes()} events · {graph.number_of_edges()} causal relations")
    style = st.radio("Graph layout", ["Chronological", "Causal structure"], horizontal=True)
    chronological = style == "Chronological"
    if section == "Timeline Repair":
        show_repair(scenario, selected, chronological)
    elif section == "Graph Builder":
        show_graph(graph, layout=layout_timeline(graph, chronological=chronological))
        show_event_details(graph)
        st.json(scenario.data, expanded=False)
    else:
        report = detect_paradoxes(graph, scenario.constraints)
        shown, = graph_scope(graph, report)
        show_graph(shown, report, layout=layout_timeline(shown, chronological=chronological))
        show_event_details(shown)
        if report.consistent:
            st.success("Consistent under the selected rules")
        else:
            st.error("Inconsistent under the selected rules")
        st.subheader("Causal cycles")
        st.caption(f"{len(report.components)} strongly connected components")
        if report.cycles:
            for cycle in report.cycles:
                st.write(" → ".join(cycle.event_ids))
        else:
            st.write("No causal cycle found.")
        st.subheader("Consistency violations")
        if not report.violations:
            st.write("No consistency violations found.")
        for item in report.violations:
            st.markdown(f"**{item.kind.value.title()} · `{item.rule}`**")
            st.write(item.explanation)
            st.caption("Events: " + ", ".join(
                f"{event} ({graph.nodes[event]['label']})" if event in graph else f"{event} (missing)"
                for event in item.event_ids))
            if item.relations:
                st.caption("Relations: " + ", ".join(f"{source} → {target}" for source, target in item.relations))
else:
    show_benchmarks(section)
