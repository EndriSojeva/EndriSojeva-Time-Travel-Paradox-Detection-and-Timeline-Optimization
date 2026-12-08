"""Streamlit shell for the academic timeline analysis project."""

import json
from dataclasses import asdict, replace
from functools import partial
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from statistics import median
from subprocess import SubprocessError
from time import perf_counter

import altair as alt
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd
import streamlit as st

from ui_language import formatter, in_albanian, input_error, tr, trace_action

import scenario_editor
from timetravel.algorithms.dfs import find_cycle
from timetravel.algorithms.kosaraju import kosaraju_components
from timetravel.algorithms.tarjan import strongly_connected_components
from timetravel.detection import detect_paradoxes, explain_travel
from timetravel.measurement import WorkloadMetrics, measure_workload
from timetravel.operations import TravelStatus
from timetravel.repair import RAW_PREFIX_LIMIT, RepairStatus, SearchLimits, default_edits, repair_timeline
from timetravel.reporting import scenario_report
from timetravel.scenarios import parse_scenario
from timetravel.visualization import (
    CYCLE, PREREQUISITE, TRAVEL, conflict_subgraph, draw_search_tree, draw_timeline, layout_timeline,
)


def show_figure(figure):
    try:
        with BytesIO() as image:
            figure.savefig(image, format="png", dpi=180)
            st.image(image.getvalue())
    finally:
        plt.close(figure)


def localized_table(rows):
    data = pd.DataFrame(rows)
    if in_albanian():
        for field in ("Status", "Operation", "Reason"):
            if field in data:
                data[field] = data[field].map(lambda value: tr(value) if isinstance(value, str) else value)
    return data.rename(columns=tr)


def show_graph(graph, report=None, *, layout, protected=(), changed=(), removed=(), violation=None):
    violations = (violation,) if violation is not None else report.violations if report else ()
    problems = {event for item in violations for event in item.event_ids}
    cycle_edges = {relation for cycle in report.cycles for relation in cycle.relations} if report and not violation else set()
    figure = draw_timeline(graph, problem_nodes=problems, cycle_edges=cycle_edges, layout=layout,
                           protected_nodes=protected, changed_nodes=changed, removed_nodes=removed,
                           evidence_edges=violation.relations if violation else (),
                           prerequisites=(violation.prerequisite,) if violation and violation.prerequisite else (),
                           translate=tr)
    show_figure(figure)


def comparison_panels(layout):
    if len(layout.timestamps) > 6 or len({node for node, _ in layout.positions}) > 8:
        return st.container(), st.container()
    return st.columns(2)


def graph_scope(graph, report, *others, changed=()):
    states = (graph, *others)
    violations = report.violations if report else ()
    problems = {event for item in violations for event in item.event_ids}
    evidence = {edge for item in violations for edge in item.relations}
    ids = set().union(*(state.nodes for state in states))
    large = len(ids) > 24 or any(state.number_of_edges() > 100 for state in states)
    choices = ["Event window" if large else "Full graph"]
    if problems & ids:
        choices.append("Conflicts only")
    if changed:
        choices.append("Edited events")
    scope = st.radio(tr("Graph scope"), choices, format_func=formatter(), horizontal=True,
                     index=int(large and len(choices) > 1)) if (
        len(choices) > 1) else choices[0]
    if scope == "Full graph":
        return states
    if scope == "Conflicts only":
        st.caption(tr("Shows events named in the original conflicts and relations between those events."))
        ids &= problems | {node for edge in evidence for node in edge}
    elif scope == "Edited events":
        ids &= set(changed)
    times = {node: data["time"] for state in reversed(states) for node, data in state.nodes(data=True) if node in ids}
    ordered = sorted(ids, key=lambda node: (times[node], node))
    page = st.number_input(tr("Event page"), 1, (len(ordered) + 23) // 24, 1) if len(ordered) > 24 else 1
    selected = ordered[(page - 1) * 24:page * 24]
    states = tuple(conflict_subgraph(state, selected) for state in states)
    if large:
        st.caption(tr("Showing {selected} of {total} events in this scope and up to 100 relations per panel.",
                      selected=len(selected), total=len(ids)))
    limited = []
    for state in states:
        edges = set(sorted(state.edges, key=lambda edge: (edge not in evidence, edge))[:100])
        limited.append(nx.subgraph_view(state, filter_edge=lambda a, b, edges=edges: (a, b) in edges))
    return tuple(limited)


def show_event_details(graph):
    if not graph:
        return
    with st.expander(tr("Event details ({count})", count=len(graph))):
        st.dataframe(localized_table([{"ID": node, "Event": tr(data["label"]), "Time": str(data["time"]),
                       "Location": tr(data.get("location")), "Status": data.get("status")}
                      for node, data in sorted(graph.nodes(data=True), key=lambda item: (item[1]["time"], item[0]))]),
                     hide_index=True)


def measure_run(call, *, timeout):
    try:
        return measure_workload(call, timeout=timeout)
    except (OSError, SubprocessError):
        start = perf_counter()
        result = call()
        return result, WorkloadMetrics(perf_counter() - start, None, None)


def show_run_metrics(label, metrics):
    first, second, third = st.columns(3)
    first.metric(tr("{label} time", label=tr(label)), f"{metrics.elapsed_seconds * 1_000:.2f} ms")
    python_peak = "N/A" if metrics.peak_python_bytes is None else f"{metrics.peak_python_bytes / 1024:.2f} KiB"
    resident = "N/A" if metrics.peak_resident_bytes is None else f"{metrics.peak_resident_bytes / 1024**2:.2f} MiB"
    second.metric(tr("{label} Python peak", label=tr(label)), python_peak,
                  help=tr("Peak Python allocations in a separate traced replay under the same limits."))
    third.metric(tr("{label} resident peak", label=tr(label)), resident,
                 help=tr("Lifetime resident peak of the isolated process, including startup and input."))


def scenario_detection(scenario, scenario_key):
    cached_key, cached_result = st.session_state.get("measured-detection", (None, None))
    if cached_key != scenario_key:
        cached_result = measure_run(partial(detect_paradoxes, scenario.graph, scenario.constraints), timeout=60)
        st.session_state["measured-detection"] = (scenario_key, cached_result)
    return cached_result


def violation_explanation(graph, item):
    if not in_albanian():
        return item.explanation

    def status(node):
        return tr(graph.nodes[node].get("status", "occurred") if node in graph else "missing")

    if item.rule == "causal_prerequisite":
        cause, event = item.event_ids
        return f"Ngjarja {event} figuron si e kryer. Shkaku i saj i deklaruar, {cause}, ka statusin «{status(cause)}»."
    if item.prerequisite:
        required, event = item.prerequisite
        return f"Ngjarja {event} figuron si e kryer dhe kërkon ngjarjen {required}, me status «{status(required)}»."
    if item.state_conflict:
        return "Ngjarjet deklarojnë vlera të papajtueshme për të njëjtin atribut në të njëjtën kohë."
    if item.rule == "required_event":
        event, = item.event_ids
        return f"Ngjarja e detyrueshme {event} ka statusin «{status(event)}»."
    if item.rule == "active_travel":
        departure, arrival = item.event_ids
        return (f"Udhëtimi aktiv nga {departure} në {arrival} kërkon që nisja dhe mbërritja të jenë të kryera "
                "dhe që lidhja e udhëtimit të jetë e regjistruar.")
    if item.rule == "double_presence":
        return "I njëjti entitet figuron në vende të ndryshme në të njëjtën kohë."
    if item.rule == "forbidden_cycle":
        return "Politika e zgjedhur e vijës kohore ndalon këtë cikël të orientuar."
    return item.explanation


def show_violation(graph, item):
    rule = tr(item.rule.replace("_", " ")) if in_albanian() else item.rule
    st.markdown(f"**{tr(item.kind.value.title())} · `{rule}`**")
    st.write(violation_explanation(graph, item))
    st.caption(tr("Events: ") + ", ".join(
        f"{event} ({tr(graph.nodes[event]['label'])})" if event in graph else f"{event} ({tr('missing')})"
        for event in item.event_ids))
    if item.relations:
        st.caption(tr("Relations: ") + ", ".join(f"{source} → {target}" for source, target in item.relations))
    if item.prerequisite:
        required, dependent = item.prerequisite
        st.caption(tr("Declared prerequisite: {required} → {dependent}", required=required, dependent=dependent))
    if item.state_conflict:
        conflict = item.state_conflict
        st.caption(tr("Conflicting facts for {entity}.{attribute}: {values}",
                      entity=conflict.entity, attribute=conflict.attribute, values=", ".join(conflict.values)))


def show_interventions(graph):
    effects = graph.graph.get("interventions", ())
    if not effects:
        return
    rows = []
    for effect in effects:
        action = graph.graph["travel_actions"][effect.travel_action_id]
        if action.status != TravelStatus.ACTIVE:
            outcome = "Withdrawn"
        elif effect.event_id not in graph:
            outcome = "Target removed"
        else:
            outcome = "Applied"
        changes = [tr("status = {status}", status=tr(effect.status))] if effect.status is not None else []
        if effect.state_changes is not None:
            facts = ", ".join(f"{item.entity}.{item.attribute} = {item.value}" for item in effect.state_changes)
            changes.append(tr("state changes = {facts}", facts=facts or tr("none")))
        rows.append({"Trip": action.id, "Event": effect.event_id, "Effect": ", ".join(changes), "Status": outcome})
    with st.expander(tr("Intervention effects")):
        st.dataframe(localized_table(rows), hide_index=True)


def show_trip_evidence(graph, report, evidence, scenario_key, chronological):
    if not evidence:
        return
    translate = formatter()

    def trip_label(index):
        if index is None:
            return translate("Select a trip")
        item = evidence[index]
        endpoints = f"{item.departure} → {item.arrival}"
        return f"{item.action_id} · {endpoints}" if item.action_id else endpoints

    with st.expander(tr("Evidence by trip"), expanded=len(evidence) > 1):
        st.caption(tr("Trips in the same cyclic component can have different paths. "
                      "The listed links and intervention targets connect trips to recorded violations."))
        selected = st.selectbox(tr("Focus on a trip"), [None, *range(len(evidence))],
                                format_func=trip_label, key=f"trip-evidence-{scenario_key}")
        if selected is None:
            return
        item = evidence[selected]
        if item.cycle:
            st.caption(tr("Cyclic component {number}", number=item.cyclic_component))
            st.write(" → ".join(item.cycle.event_ids))
        else:
            st.caption(tr("No cycle witness for this trip."))
        for title, numbers in (("Violations linked to the route", item.route_violations),
                               ("Violations involving an intervention target", item.intervention_violations)):
            if numbers:
                st.caption(f"{tr(title)} · {', '.join(map(str, numbers))}")
        numbers = sorted(set(item.route_violations) | set(item.intervention_violations))
        if not numbers:
            st.caption(tr("No recorded violation linked to this trip."))
        violations = tuple(report.violations[number - 1] for number in numbers)
        nodes = {item.departure, item.arrival}
        if item.cycle:
            nodes.update(item.cycle.event_ids)
        nodes.update(event for violation in violations for event in violation.event_ids)
        shown = graph.subgraph(nodes)
        if len(shown) <= 24 and shown.number_of_edges() <= 100:
            selected_report = replace(report, cycles=(item.cycle,) if item.cycle else (), violations=violations)
            show_graph(shown, selected_report, layout=layout_timeline(shown, chronological=chronological))
        else:
            st.caption(tr("This trip exceeds the graph display limit. The JSON report includes its full evidence."))
        for number, violation in zip(numbers, violations, strict=True):
            st.caption(tr("Violation {number}", number=number))
            show_violation(graph, violation)


def show_detection(scenario, scenario_key, chronological):
    graph = scenario.graph
    report, metrics = scenario_detection(scenario, scenario_key)
    show_run_metrics("Detection", metrics)
    if report.consistent:
        st.success(tr("Consistent under the selected rules"))
    else:
        st.error(tr("Inconsistent under the selected rules"))

    def focus_label(index, translate=formatter()):
        if index is None:
            return translate("All violations")
        item = report.violations[index]
        return f"{index + 1}. {translate(item.rule.replace('_', ' '))} · {', '.join(item.event_ids)}"

    focus = st.selectbox(tr("Focus on a violation"), [None, *range(len(report.violations))],
                         format_func=focus_label, key=f"violation-{scenario_key}") if report.violations else None
    violation = report.violations[focus] if focus is not None else None
    related_effects = []
    if violation:
        nodes = set(violation.event_ids)
        for effect in graph.graph.get("interventions", ()):
            if effect.event_id in violation.event_ids:
                trip = graph.graph["travel_actions"][effect.travel_action_id]
                related_effects.append((effect, trip))
                nodes.update(trip.endpoints)
        focused = conflict_subgraph(graph, nodes)
        shown, = graph_scope(focused, None)
    else:
        shown, = graph_scope(graph, report)
    protected = scenario.data.get("protected_events", [])
    has_effects = bool(scenario.data.get("interventions"))
    compare = has_effects and st.checkbox(tr("Compare before and after intervention effects"))
    baseline_report = None
    if compare:
        cached_key, baseline_graph, baseline_report = st.session_state.get("detection-baseline", (None, None, None))
        if cached_key != scenario_key:
            content = json.dumps({**scenario.data, "interventions": []})
            baseline = parse_scenario(content)
            baseline_graph = baseline.graph
            baseline_report = detect_paradoxes(baseline_graph, baseline.constraints)
            st.session_state["detection-baseline"] = (scenario_key, baseline_graph, baseline_report)
        before = baseline_graph.subgraph(shown.nodes)
        layout = layout_timeline(before, shown, chronological=chronological)
        left, right = comparison_panels(layout)
        for panel, title, state, state_report, selected in (
            (left, "Before effects", before, baseline_report, None),
            (right, "After effects", shown, report, violation),
        ):
            with panel:
                st.markdown(f"**{tr(title)}**")
                status = "Consistent" if state_report.consistent else "Inconsistent"
                st.caption(tr("{status} · {count} violations in the full timeline",
                              status=tr(status), count=len(state_report.violations)))
                show_graph(state, state_report, layout=layout, protected=protected, violation=selected)
        st.caption(tr("Both timelines include the declared trips. The comparison isolates their intervention effects."))
    else:
        show_graph(shown, report, layout=layout_timeline(shown, chronological=chronological),
                   protected=protected, violation=violation)
    show_event_details(shown)
    show_interventions(graph)

    st.subheader(tr("Causal cycles"))
    if report.cycles:
        for cycle in report.cycles:
            st.write(" → ".join(cycle.event_ids))
    else:
        st.write(tr("No causal cycle found."))
    st.caption(tr("{count} strongly connected components in the full timeline", count=len(report.components)))
    cached_key, evidence = st.session_state.get("travel-evidence", (None, ()))
    if cached_key != scenario_key:
        evidence = explain_travel(graph, report)
        st.session_state["travel-evidence"] = (scenario_key, evidence)
    show_trip_evidence(graph, report, evidence, scenario_key, chronological)
    st.subheader(tr("Consistency violations"))
    if not report.violations:
        st.write(tr("No consistency violations found."))
    if baseline_report is not None:
        def identity(item):
            return item.rule, item.event_ids, item.relations, item.prerequisite

        previous = {identity(item) for item in baseline_report.violations}
        added = [focus_label(index) for index, item in enumerate(report.violations) if identity(item) not in previous]
        if added:
            st.caption(tr("New violations after effects: ") + " | ".join(added))
    if violation:
        if related_effects:
            st.markdown(tr("**Recorded steps for the selected evidence**"))
            steps = []
            for effect, trip in related_effects:
                source, destination = trip.endpoints
                detail = (tr("sets {event} to {status}", event=effect.event_id, status=tr(effect.status))
                          if effect.status else tr("affects {event}", event=effect.event_id))
                if effect.state_changes is not None:
                    detail += tr(" and replaces its state facts")
                steps.extend((tr("Trip {trip} goes from {source} to {destination}.",
                                 trip=trip.id, source=source, destination=destination),
                              tr("Its declared intervention {detail}.", detail=detail)))
            steps.append(tr("The consistency rule evaluates the resulting facts."))
            st.markdown("\n".join(f"{index}. {step}" for index, step in enumerate(steps, 1)))
        states = [f"{event} = {tr(graph.nodes[event]['status'] if event in graph else 'missing')}"
                  for event in violation.event_ids]
        st.caption(tr("Recorded event states: ") + " · ".join(states))
        show_violation(graph, violation)
    else:
        for item in report.violations:
            show_violation(graph, item)
    st.download_button(tr("Download detection report"), scenario_report(scenario, report, metrics, travel_evidence=evidence),
                       "detection-report.json", "application/json")
    st.button(tr("Open Timeline Repair"), on_click=lambda: st.session_state.update(workspace="Timeline Repair"))


def show_pruning(metrics, limit_reason):
    decision_share = metrics.exact_prefix_discard_share_pct
    raw_share = metrics.raw_prefix_space_pruned_pct
    left, right = st.columns(2)
    left.metric(tr("Exact decisions pruned"), "N/A" if decision_share is None else f"{decision_share:.2f}%",
                help=tr("Cost-bound and dominance cuts divided by those cuts plus exact expansions."))
    right.metric(tr("Raw prefix space pruned"), "N/A" if raw_share is None else f"{raw_share:.2f}%",
                 help=tr("Skipped descendants divided by all nonempty ordered prefixes. Available for small catalogs."))
    if limit_reason:
        st.caption(tr("Pruning shares describe decisions observed before the search limit."))


def show_repair_bounds(result):
    lower, upper = result.cost_lower_bound, result.cost_upper_bound
    if lower is None:
        return
    first, second, third = st.columns(3)
    first.metric(tr("Certified lower bound"), str(lower))
    second.metric(tr("Best feasible cost"), "—" if upper is None else str(upper))
    third.metric(tr("Maximum cost gap"), "—" if upper is None else str(upper - lower))
    if upper is None:
        st.caption(tr("The lower bound applies if a feasible repair exists."))
    elif not result.minimum_cost_proven:
        st.caption(tr("The minimum repair cost is between {lower} and {upper}.", lower=lower, upper=upper))


REPAIR_METHODS = {"Branch and Bound": "branch_and_bound", "Greedy": "greedy",
                  "Beam Search": "beam_search", "ILP": "ilp"}
REPAIR_LABELS = {method: label for label, method in REPAIR_METHODS.items()}


def show_repair(scenario, filename, chronological):
    graph = scenario.graph
    report, detection_metrics = scenario_detection(scenario, filename)
    st.subheader(tr("Original timeline"))
    show_run_metrics("Detection", detection_metrics)
    show_interventions(graph)
    if report.violations:
        for item in report.violations:
            show_violation(graph, item)
    else:
        st.success(tr("The original timeline is consistent under the selected rules."))

    with st.form("repair_options"):
        method = REPAIR_METHODS[st.selectbox(tr("Algorithm"), list(REPAIR_METHODS), key="repair-method")]
        if scenario.repair_edits is not None:
            st.caption(tr("Using {count} distinct repair options from the scenario JSON.",
                          count=len(set(scenario.repair_edits))))
        protected = st.multiselect(tr("Protected events"), list(graph), default=scenario.data.get("protected_events", []))
        first, second, third, fourth = st.columns(4)
        candidates = first.number_input(tr("Max edit attempts"), min_value=0, max_value=50_000, value=5_000)
        seconds = second.number_input(tr("Max search seconds"), min_value=0.0, max_value=60.0, value=5.0)
        alternatives = third.number_input(tr("Max alternatives returned"), min_value=1, max_value=10, value=3)
        explored = fourth.number_input(tr("Max alternatives explored"), min_value=0, max_value=50_000, value=5_000)
        trace = st.checkbox(tr("Record a search tree"), help=tr("Records up to 30 decisions in Branch-and-Bound."))
        width = st.number_input(tr("Beam width"), min_value=1, max_value=32, value=4,
                                help=tr("Maximum partial timelines retained per level in Beam Search."))
        st.caption(tr("ILP and the four-way comparison request one alternative. "
                      "ILP uses Branch-and-Bound when the catalog or solver is unsupported."))
        submitted = st.form_submit_button(tr("Find repairs"))
        compare_four = st.form_submit_button(tr("Compare all four algorithms"), type="primary")
        compare = st.form_submit_button(tr("Compare all three algorithms"))
    if submitted or compare or compare_four:
        catalog = scenario.repair_edits
        if catalog is None:
            catalog = default_edits(graph, frozenset(protected))
        limits = SearchLimits(candidates, seconds, 1 if method == "ilp" or compare_four else alternatives, explored)
        runs = {}
        algorithms = list(REPAIR_METHODS.values())
        selected = algorithms if compare_four else algorithms[:-1] if compare else [method]
        for algorithm in selected:
            exact = algorithm == "branch_and_bound"
            options = {"beam_width": width} if algorithm == "beam_search" else {}
            call = partial(
                repair_timeline, graph, scenario.constraints, edits=catalog, protected_events=protected,
                method=algorithm, limits=limits, track_prefix_pruning=exact and len(set(catalog)) <= RAW_PREFIX_LIMIT,
                trace_limit=30 if trace and exact and not (compare or compare_four) else 0, **options,
            )
            runs[algorithm] = measure_run(call, timeout=45 + 2 * seconds)
        method = method if method in runs else "branch_and_bound"
        result, repair_metrics = runs[method]
        configuration = {"method": method, "limits": asdict(limits), "protected_events": protected,
                         "catalog": [asdict(edit) for edit in dict.fromkeys(catalog)]}
        if method == "beam_search":
            configuration["beam_width"] = width
        st.session_state["latest-repair"] = (filename, result, tuple(protected), repair_metrics, configuration,
                                             detection_metrics)
        comparison = [
            {"Algorithm": REPAIR_LABELS[algorithm], "Method used": REPAIR_LABELS[run.method_used],
             "Cost": str(run.best.total_cost) if run.best else "—",
             "Minimum proven": run.minimum_cost_proven, "Status": run.status.value.replace("_", " "),
             "Edit attempts": run.metrics.candidates_explored, "Distinct timelines": run.metrics.alternatives_explored,
             "Time (ms)": round(measurement.elapsed_seconds * 1_000, 2),
             "Python peak (KiB)": round(measurement.peak_python_bytes / 1024, 2)
             if measurement.peak_python_bytes is not None else None,
             "Resident peak (MiB)": round(measurement.peak_resident_bytes / 1024**2, 2)
             if measurement.peak_resident_bytes is not None else None}
            for algorithm, (run, measurement) in runs.items()
        ] if compare or compare_four else []
        st.session_state["repair-comparison"] = (filename, comparison, width)
    compared_key, comparison, compared_width = st.session_state.get("repair-comparison", (None, [], None))
    if compared_key == filename and comparison:
        st.subheader(tr("Comparison on this scenario"))
        st.caption(tr("Same catalog, protections and search limits. Beam width was {width}. "
                      "Search tree recording is available for individual runs.", width=compared_width))
        st.dataframe(localized_table(comparison), hide_index=True)
    stored_file, stored_result, used_protection, repair_metrics, configuration, _ = st.session_state.get(
        "latest-repair", (None, None, (), None, None, None))
    result = stored_result if stored_file == filename else None
    labels = {
        RepairStatus.ALREADY_CONSISTENT: "Already consistent at zero cost",
        RepairStatus.HEURISTIC: "Valid heuristic repair. Global optimality is unproven.",
        RepairStatus.OPTIMAL: "Minimum repair cost proven for the current edit catalog",
        RepairStatus.NO_IMPROVEMENT: "The heuristic found no valid repair in the explored states",
        RepairStatus.NO_SOLUTION: "No valid repair exists in the current edit catalog",
    }
    if result is not None:
        if configuration["method"] == "ilp" and result.method_used != "ilp":
            st.caption(tr("This run used Branch-and-Bound in place of ILP."))
        if result.status == RepairStatus.LIMIT_REACHED:
            message = ("Search stopped at the {reason} limit. The minimum cost is proven, but the search for alternatives is incomplete."
                       if result.minimum_cost_proven else
                       "Search stopped at the {reason} limit. Optimality is unproven.")
            st.info(tr(message, reason=tr(result.limit_reason)))
        else:
            st.info(tr(labels[result.status]))
        show_run_metrics("Repair", repair_metrics)
        metrics = result.metrics
        columns = st.columns(4)
        columns[0].metric(tr("Edit attempts"), metrics.candidates_explored)
        columns[1].metric(tr("Alternatives explored"), metrics.alternatives_explored)
        columns[2].metric(tr("States expanded"), metrics.expanded)
        columns[3].metric(tr("Pruned"), metrics.pruned)
        if result.method_used in ("branch_and_bound", "ilp"):
            show_repair_bounds(result)
        if result.method_used == "branch_and_bound":
            show_pruning(metrics, result.limit_reason)
        elif configuration["method"] == "beam_search":
            st.metric(tr("Candidates dropped by beam width"), metrics.beam_width_pruned)
        if result.trace:
            show_search_trace(result)
        st.download_button(tr("Download repair report"), scenario_report(
            scenario, report, detection_metrics, repair=result, configuration=configuration,
            measurement=repair_metrics), "repair-report.json", "application/json")
    if result is None or result.best is None:
        shown, = graph_scope(graph, report)
        show_graph(shown, report, layout=layout_timeline(shown, chronological=chronological),
                   protected=used_protection if result else protected)
        show_event_details(shown)
        return

    choices = {alt.id: alt for alt in result.alternatives}
    selected = st.selectbox(tr("Repair alternative"), list(choices), disabled=len(choices) == 1)
    alternative = choices[selected]
    st.metric(tr("Total repair cost"), str(alternative.total_cost))
    st.caption(tr("Changed events: {events}", events=", ".join(alternative.changed_events) or tr("none")))
    changed = ", ".join(f"{a} → {b}" for a, b in alternative.changed_relations)
    st.caption(tr("Changed relations: {relations}", relations=changed or tr("none")))
    if alternative.edits:
        st.table(localized_table([{"Operation": edit.operation, "Cost": edit.cost,
                   "Target": getattr(edit.before or edit.after, "id", None)
                   or f"{edit.before.source} → {edit.before.target}"}
                  for edit in alternative.edits]))
    removed = set(graph) - set(alternative.graph)
    edited = set(alternative.changed_events) | {event for edge in alternative.changed_relations for event in edge}
    before, after = graph_scope(graph, report, alternative.graph, changed=edited)
    shared_layout = layout_timeline(before, after, chronological=chronological)
    left, right = comparison_panels(shared_layout)
    with left:
        st.markdown(tr("**Original**"))
        show_graph(before, report, layout=shared_layout, protected=used_protection, changed=edited, removed=removed)
        show_event_details(before)
    with right:
        st.markdown(tr("**Repaired · consistent**"))
        show_graph(after, alternative.report, layout=shared_layout, protected=used_protection, changed=edited)
        show_event_details(after)
        show_interventions(alternative.graph)


def show_search_trace(result):
    trace = result.trace
    with st.expander(tr("Branch-and-Bound search tree")):
        show_figure(draw_search_tree(trace, translate=tr))
        if trace.truncated:
            st.caption(tr("The tree shows the first 30 recorded decisions. The counters describe the full search."))
        if trace.greedy_upper_bound is not None:
            st.caption(tr("Greedy preview found a feasible bound of {cost}.", cost=trace.greedy_upper_bound))
        if result.best and not any(node.path == trace.best_path and node.status == "solution" for node in trace.nodes):
            st.caption(tr("The best repair was found outside the recorded exact-search nodes."))
        st.dataframe(localized_table([
            {"Node": i, "Edit": trace_action(node.action),
             "Status": ("best solution" if node.path == trace.best_path and node.status == "solution" else node.status),
             "Lower bound": str(node.lower_bound) if node.lower_bound is not None else None,
             "Upper bound": str(node.upper_bound) if node.upper_bound is not None else None, "Reason": node.reason}
            for i, node in enumerate(trace.nodes, 1)
        ]), hide_index=True)


def show_live_comparison(upload, edited, use_edited):
    st.subheader(tr("Live traversal comparison"))
    try:
        scenario, key, name = select_scenario(upload, edited, use_edited, show_picker=True)
    except (ValueError, OSError, RecursionError) as error:
        st.error(tr("Cannot load timeline: {error}", error=input_error(error)))
        return
    graph = scenario.graph
    st.caption(f"{tr(name)} · " + tr("{events} events · {relations} causal relations",
                                     events=len(graph), relations=graph.number_of_edges()))
    st.caption(tr("DFS returns one cycle witness. Tarjan and Kosaraju return the full SCC partition."))
    if st.button(tr("Run traversal comparison")):
        reference = {frozenset(component) for component in nx.strongly_connected_components(graph)}
        cyclic = any(len(component) > 1 for component in reference) or bool(nx.number_of_selfloops(graph))
        rows = []
        for label, algorithm in (("DFS", find_cycle), ("Tarjan", strongly_connected_components),
                                 ("Kosaraju", kosaraju_components)):
            trials = [measure_run(partial(algorithm, graph), timeout=60) for _ in range(3)]
            if label == "DFS":
                correct = all((result is not None) == cyclic and (result is None or (
                    result[0] == result[-1] and all(graph.has_edge(a, b) for a, b in zip(result, result[1:]))))
                    for result, _ in trials)
            else:
                correct = all({frozenset(component) for component in result} == reference for result, _ in trials)
            measurements = [metric for _, metric in trials]
            python_peaks = [metric.peak_python_bytes for metric in measurements if metric.peak_python_bytes is not None]
            resident_peaks = [metric.peak_resident_bytes for metric in measurements if metric.peak_resident_bytes is not None]
            rows.append({"Algorithm": label, "Median time (ms)": median(m.elapsed_seconds for m in measurements) * 1000,
                         "Median Python peak (KiB)": median(python_peaks) / 1024 if python_peaks else None,
                         "Median resident peak (MiB)": median(resident_peaks) / 1024**2 if resident_peaks else None,
                         "Checks passed": correct, "Trials": len(trials)})
        st.session_state["live-traversal-comparison"] = key, rows
    stored_key, rows = st.session_state.get("live-traversal-comparison", (None, []))
    if stored_key == key and rows:
        metrics = ["Median time (ms)", "Median Python peak (KiB)", "Median resident peak (MiB)"]
        metric = st.selectbox(tr("Chart metric"), metrics, format_func=formatter(), key="live-traversal-metric")
        chart = alt.Chart(pd.DataFrame(rows)).mark_bar(color=CYCLE).encode(
            x=alt.X(field=metric, type="quantitative", title=tr(metric)),
            y=alt.Y("Algorithm:N", title=None, sort=["DFS", "Tarjan", "Kosaraju"]),
            tooltip=[alt.Tooltip("Algorithm:N", title=tr("Algorithm")),
                     alt.Tooltip(field=metric, type="quantitative", title=tr(metric), format=".3f")],
        ).properties(height=150)
        st.altair_chart(chart)
        st.dataframe(localized_table(rows), hide_index=True)
        st.download_button(tr("Download traversal comparison"), pd.DataFrame(rows).to_csv(index=False),
                           "traversal-comparison.csv", "text/csv")
    st.button(tr("Compare repair methods"), on_click=lambda: st.session_state.update(workspace="Timeline Repair"))


def show_extended_scaling():
    root = Path(__file__).parent / "results" / "scaling"
    sources = {"baseline": "Baseline", "current": "With improvements"}
    timings = root / "paired_timing.csv"
    if not timings.is_file() or any(not (root / folder / "summary.csv").is_file() for folder in sources):
        return
    fields = {"suite", "scenario", "family", "algorithm", "events", "relations", "contradictions",
              "peak_python_bytes_median", "peak_resident_bytes_median", "correct_trials", "cost_median",
              "candidates_explored_median", "exact_prefix_discard_share_pct_median", "certified_minimum_trials"}
    data = pd.concat([
        pd.read_csv(root / folder / "summary.csv", usecols=fields).assign(version=tr(label))
        for folder, label in sources.items()
    ], ignore_index=True)
    version_names = {"seconds_before": tr(sources["baseline"]), "seconds_after": tr(sources["current"])}
    paired = pd.read_csv(timings).groupby(["scenario", "algorithm"], as_index=False)[list(version_names)].median()
    paired = paired.rename(columns=version_names).melt(
        id_vars=["scenario", "algorithm"], var_name="version", value_name="paired_seconds")
    data = data.merge(paired, on=["scenario", "algorithm", "version"], validate="one_to_one")
    data["runtime_ms"] = (data["paired_seconds"] * 1_000).round(2)
    data["peak_python_mib"] = (data["peak_python_bytes_median"] / 1024**2).round(2)
    data["peak_resident_mib"] = (data["peak_resident_bytes_median"] / 1024**2).round(2)
    palette = alt.Scale(domain=[tr(label) for label in sources.values()], range=["#925516", CYCLE])
    with st.expander(tr("Extended scaling experiment")):
        st.caption(tr("Same machine and workloads. Times are medians of three alternating pairs. "
                      "Memory and search counters come from separate trials."))
        detection, repair = st.tabs([tr("Detection"), tr("Repair")])
        with detection:
            samples = data[data["suite"] == "detection"]
            method = st.selectbox(tr("Algorithm"), ["detector", "dfs", "tarjan"], key="scaling-algorithm")
            selected = samples[samples["algorithm"] == method]
            graph = alt.Chart(selected).mark_line(point=True).encode(
                x=alt.X("events:Q", title=tr("Events"), scale=alt.Scale(type="log"),
                        axis=alt.Axis(values=sorted(set(selected["events"].astype(int))), format="~s")),
                y=alt.Y("runtime_ms:Q", title=tr("Runtime (ms)")),
                color=alt.Color("version:N", title=tr("Version"), scale=palette),
                tooltip=[alt.Tooltip("version:N", title=tr("Version")),
                         alt.Tooltip("events:Q", title=tr("Events"), format=",d"),
                         alt.Tooltip("runtime_ms:Q", title=tr("Runtime (ms)"), format=".2f")],
            ).properties(height=270)
            st.altair_chart(graph)
            columns = ["version", "events", "relations", "runtime_ms", "peak_python_mib",
                       "peak_resident_mib", "correct_trials"]
            st.dataframe(localized_table(selected[columns]), hide_index=True)
        with repair:
            exact = data[data["algorithm"] == "branch_and_bound"]
            rings = exact[exact["family"] == "conflict-ring"]
            graph = alt.Chart(rings).mark_line(point=True).encode(
                x=alt.X("contradictions:Q", title=tr("Initial contradictions"),
                        axis=alt.Axis(values=sorted(set(rings["contradictions"].astype(int))), format="d")),
                y=alt.Y("candidates_explored_median:Q", title=tr("Edit attempts")),
                color=alt.Color("version:N", title=tr("Version"), scale=palette),
                tooltip=[alt.Tooltip("version:N", title=tr("Version")),
                         alt.Tooltip("contradictions:Q", title=tr("Initial contradictions"), format="d"),
                         alt.Tooltip("candidates_explored_median:Q", title=tr("Edit attempts"), format="d")],
            ).properties(height=270)
            st.altair_chart(graph)
            columns = ["version", "scenario", "contradictions", "cost_median", "candidates_explored_median",
                       "exact_prefix_discard_share_pct_median", "certified_minimum_trials", "runtime_ms",
                       "peak_python_mib", "peak_resident_mib"]
            st.dataframe(localized_table(exact[columns]), hide_index=True)
        downloads = st.columns(3)
        for (folder, label), column in zip(sources.items(), downloads[:2], strict=True):
            column.download_button(tr("Download CSV · {version}", version=tr(label)),
                                   (root / folder / "raw.csv").read_bytes(),
                                   file_name=f"scaling-{folder}.csv", mime="text/csv")
        downloads[2].download_button(tr("Download paired timings"), timings.read_bytes(),
                                     file_name="scaling-paired-timing.csv", mime="text/csv")


def show_repair_performance(rows):
    left, right = st.columns(2)
    methods = list(REPAIR_METHODS.values())
    sizes = sorted(rows["events"].unique())
    algorithms = left.multiselect(tr("Algorithms"), methods, default=methods,
                                  format_func=REPAIR_LABELS.__getitem__, key="repair-performance-methods")
    events = right.multiselect(tr("Event counts"), sizes, default=sizes, key="repair-performance-size")
    filtered = rows[rows["method"].isin(algorithms) & rows["events"].isin(events)].copy()
    if filtered.empty:
        st.info(tr("Select at least one algorithm and event count."))
        return
    metrics = {"Runtime (ms)": "runtime_ms", "Python peak (KiB)": "peak_python_kib",
               "Resident peak (MiB)": "peak_resident_mib", "Best feasible cost": "numeric_cost",
               "Edit attempts": "attempts"}
    metric = st.selectbox(tr("Chart metric"), list(metrics), format_func=formatter(), key="repair-performance-metric")
    field = metrics[metric]
    filtered["runtime_ms"] = filtered["seconds"] * 1000
    filtered["peak_python_kib"] = filtered["python_peak_bytes"] / 1024
    filtered["peak_resident_mib"] = filtered["resident_bytes"] / 1024**2
    filtered["numeric_cost"] = filtered["upper"].map(lambda value: float(Fraction(value)) if pd.notna(value) else None)
    filtered["Algorithm"] = filtered["method"].map(REPAIR_LABELS)
    filtered["Method used"] = filtered["method_used"].map(REPAIR_LABELS)
    chart = alt.Chart(filtered).mark_circle(size=105, opacity=0.8, stroke="white", strokeWidth=1).encode(
        x=alt.X("events:Q", title=tr("Events"), axis=alt.Axis(format="d", tickMinStep=1)),
        y=alt.Y(f"{field}:Q", title=tr(metric)),
        color=alt.Color("Algorithm:N", title=tr("Algorithm"), scale=alt.Scale(
            domain=list(REPAIR_METHODS), range=["#a33260", "#a34b17", PREREQUISITE, TRAVEL])),
        tooltip=[alt.Tooltip(field=column, type=kind, title=tr(title))
                 for column, kind, title in (("scenario", "nominal", "scenario"), ("events", "quantitative", "Events"),
                                             ("Algorithm", "nominal", "Algorithm"), ("Method used", "nominal", "Method used"),
                                             (field, "quantitative", metric))],
    ).properties(height=320)
    st.altair_chart(chart)
    columns = ["scenario", "Algorithm", "Method used", "events", "runtime_ms", "peak_python_kib",
               "peak_resident_mib", "upper", "lower", "minimum_proven", "attempts", "status"]
    table = filtered[columns].rename(columns={"upper": "Best feasible cost", "lower": "Certified lower bound",
                                               "minimum_proven": "Minimum proven", "attempts": "Edit attempts",
                                               "status": "Status"})
    st.dataframe(localized_table(table), hide_index=True)
    st.download_button(tr("Download filtered results"), table.to_csv(index=False), "repair-performance.csv", "text/csv")


def show_final_measurements(suite, *, expanded=False):
    root = Path(__file__).parent / "results" / "final"
    if suite == "repair":
        path = root / ("repair-performance.json" if expanded else "repair.json")
        if not path.is_file():
            return
        st.subheader(tr("Repair measurements" if expanded else "Four-method repair experiment"))
        rows = pd.DataFrame(json.loads(path.read_bytes())["samples"])
        if expanded:
            show_repair_performance(rows)
            return
        cases = list(rows["scenario"].unique())
        case = st.selectbox(tr("Illustrative scenario"), cases,
                            index=cases.index("conflict-ring-14") if "conflict-ring-14" in cases else 0,
                            format_func=formatter(), key="final-repair-case")
        sample = rows[rows["scenario"] == case]
        budget = sample.iloc[0]
        st.caption(tr("{attempts} edit attempts · {seconds:g} seconds · {alternatives} returned alternative",
                      attempts=budget["max_edit_attempts"], seconds=budget["max_seconds"],
                      alternatives=budget["max_alternatives"]))
        st.caption(tr("The table reports the actual solver used and median measurements across the published trials."))
        table = []
        for method, trials in sample.groupby("method", sort=False):
            outcomes = trials.iloc[0]
            table.append({"Algorithm": REPAIR_LABELS[method],
                          "Method used": REPAIR_LABELS[outcomes["method_used"]],
                          "Best feasible cost": outcomes["upper"] or "—",
                          "Certified lower bound": outcomes["lower"] or "—",
                          "Status": tr("No feasible repair found") if not outcomes["upper"]
                          else tr("Minimum proven") if trials["minimum_proven"].all() else tr("Feasible repair"),
                          "Minimum proven": f"{trials['minimum_proven'].sum()}/{len(trials)}",
                          "Edit attempts": trials["attempts"].median(),
                          "Time (ms)": round(trials["seconds"].median() * 1000, 2),
                          "Resident peak (MiB)": round(trials["resident_bytes"].median() / 1024**2, 2)})
        metrics = ["Best feasible cost", "Time (ms)", "Resident peak (MiB)", "Edit attempts"]
        metric = st.selectbox(tr("Chart metric"), metrics, format_func=formatter(), key="final-repair-metric")
        points = pd.DataFrame(table)
        points["value"] = points[metric].map(
            lambda value: None if value == "—" or pd.isna(value) else float(Fraction(str(value))))
        chart = alt.Chart(points).mark_bar().encode(
            x=alt.X("value:Q", title=tr(metric)),
            y=alt.Y("Algorithm:N", title=None, scale=alt.Scale(domain=points["Algorithm"].tolist())),
            color=alt.Color("Status:N", title=tr("Status")),
            tooltip=[alt.Tooltip(f"{key}:N", title=tr(key))
                     for key in ("Algorithm", "Method used", "Status", "Minimum proven")]
                    + [alt.Tooltip("value:Q", title=tr(metric), format=".2f")],
        ).properties(height=190)
        st.altair_chart(chart)
        if metric == "Best feasible cost":
            st.caption(tr("A missing bar means no feasible cost was published for that method."))
        st.dataframe(localized_table(table), hide_index=True)
        st.download_button(tr("Download final measurements"), path.read_bytes(), path.name, "application/json")
    else:
        paths = [root / f"detection-{name}.json" for name in ("baseline", "current", "million")]
        if not all(path.is_file() for path in paths):
            return
        st.subheader(tr("Final detection measurements"))
        rows = []
        for path, label in zip(paths, ("Baseline", "With improvements", "With improvements"), strict=True):
            run = json.loads(path.read_bytes())["samples"]
            trials = run["samples"]
            rows.append({"Version": tr(label), "Events": run["events"], "Relations": run["relations"],
                         "Trials": len(trials), "Runtime (ms)": round(run["median_seconds"] * 1000, 2),
                         "Resident peak (MiB)": round(max(item["resident_bytes"] for item in trials) / 1024**2, 2),
                         "Trip evidence time (ms)": round(median(item["trip_evidence_seconds"] for item in trials) * 1000, 2)})
        paired = pd.DataFrame(rows[:2])
        st.markdown(f"**{tr('Matched 200,000-event comparison')}**")
        metrics = ["Runtime (ms)", "Resident peak (MiB)", "Trip evidence time (ms)"]
        metric = st.selectbox(tr("Chart metric"), metrics, format_func=formatter(), key="final-detection-metric")
        chart = alt.Chart(paired).mark_bar().encode(
            x=alt.X(field=metric, type="quantitative", title=tr(metric)),
            y=alt.Y("Version:N", title=None, sort=paired["Version"].tolist()),
            color=alt.Color("Version:N", legend=None),
            tooltip=[alt.Tooltip("Version:N", title=tr("Version")),
                     alt.Tooltip(field=metric, type="quantitative", title=tr(metric), format=".2f")],
        ).properties(height=105)
        st.altair_chart(chart)
        st.dataframe(localized_table(paired), hide_index=True)
        st.markdown(f"**{tr('Million-event run')}**")
        st.caption(tr("The million-event run uses a sparser graph and one trial. Trip evidence is timed separately."))
        st.dataframe(localized_table(rows[2:]), hide_index=True)
        for column, path, label in zip(st.columns(3), paths,
                                       ("Baseline", "With improvements", "Million-event run"), strict=True):
            column.download_button(tr("Download JSON · {version}", version=tr(label)),
                                   path.read_bytes(), path.name, "application/json")


def show_reference_figures(reference, names):
    with st.expander(tr("Original reference figures (English)" if in_albanian() else
                        "Published reference figures")):
        for name in names:
            path = reference / "figures" / f"{name}.png"
            if path.is_file():
                st.image(str(path))


def show_benchmarks(section):
    reference = Path(__file__).parent / "results" / "reference"
    if not (reference / "summary.csv").is_file():
        st.info(tr("Run the benchmark to generate the reference tables and figures."))
        return
    environment = json.loads((reference / "environment.json").read_text(encoding="utf-8"))
    displayed_fields = {
        "suite", "scenario", "algorithm", "events", "relations", "runtime_seconds_median",
        "peak_python_bytes_median", "peak_resident_bytes_median", "cost_median", "proven_trials",
        "candidates_explored_median", "alternatives_explored_median", "statuses", "correct_trials",
        "correctly_detected_paradoxes_median", "false_positive_paradoxes_median", "missed_paradoxes_median",
    }
    data = pd.read_csv(reference / "summary.csv", usecols=displayed_fields.__contains__)
    data["runtime_ms"] = data["runtime_seconds_median"] * 1_000
    data["peak_python_kib"] = data["peak_python_bytes_median"] / 1024
    memory_columns = ["peak_python_kib"]
    if "peak_resident_bytes_median" in data and data["peak_resident_bytes_median"].notna().any():
        data["peak_resident_mib"] = data["peak_resident_bytes_median"] / 1024**2
        memory_columns.append("peak_resident_mib")
    st.caption(tr("Source {sha} · Python {python} · {trials} trials per configuration",
                  sha=environment["source_sha"][:12], python=environment["python"],
                  trials=environment["repetitions"]))
    if section == "Algorithm Comparison":
        traversal = data[data["algorithm"].isin(["dfs", "tarjan"])]
        st.caption(tr("DFS finds one cycle witness. Tarjan returns the full SCC partition."))
        st.dataframe(localized_table(traversal[["scenario", "algorithm", "events", "relations", "runtime_ms", *memory_columns]]),
                     hide_index=True)
        columns = ["scenario", "algorithm", "cost_median", "proven_trials", "candidates_explored_median",
                   "runtime_ms", *memory_columns, "statuses"]
        if "alternatives_explored_median" in data:
            columns.insert(5, "alternatives_explored_median")
        st.dataframe(localized_table(data[data["suite"] == "repair"][columns]), hide_index=True)
        if in_albanian():
            costs = data.loc[(data["suite"] == "repair") & data["cost_median"].notna(),
                             ["scenario", "algorithm", "cost_median"]].copy()
            if not costs.empty:
                costs["scenario"] = costs["scenario"].map(lambda name: tr(f"{name}.json"))
                chart = costs.rename(columns={"scenario": "Skenari", "algorithm": "Algoritmi",
                                              "cost_median": tr("Cost (units)")})
                st.bar_chart(chart, x="Skenari", y=tr("Cost (units)"), color="Algoritmi", stack=False)
        else:
            st.image(str(reference / "figures" / "repair_costs.png"))
        st.caption(tr("A missing cost indicates that no feasible result was returned. A capped search does not prove optimality."))
        show_reference_figures(reference, ("optimization_comparison",))
    else:
        suite = st.selectbox(tr("Benchmark suite"), ["detection", "repair"],
                             format_func=lambda option, translate=formatter(): translate(option.title()),
                             key="benchmark-suite")
        if suite == "repair":
            show_final_measurements("repair", expanded=True)
            show_reference_figures(reference, ("repair_costs", "repair_search",
                                               "repair_resources_by_size", "repair_attempts_by_size"))
            return
        subset = data[data["suite"] == suite]
        methods = sorted(subset["algorithm"].unique())
        sizes = sorted(subset["events"].unique())
        left, right = st.columns(2)
        algorithms = left.multiselect(tr("Algorithms"), methods, default=methods, key=f"perf-methods-{suite}")
        events = right.multiselect(tr("Event counts"), sizes, default=sizes, key=f"perf-sizes-{suite}")
        filtered = subset[subset["algorithm"].isin(algorithms) & subset["events"].isin(events)]
        if filtered.empty:
            st.info(tr("Select at least one algorithm and event count."))
        else:
            measurements = {"Runtime (ms)": "runtime_ms", "Python peak (KiB)": "peak_python_kib"}
            if "peak_resident_mib" in memory_columns:
                measurements["Resident peak (MiB)"] = "peak_resident_mib"
            metric = st.selectbox(tr("Chart metric"), list(measurements), format_func=formatter(), key="benchmark-metric")
            units = measurements[metric]
            points = filtered[["scenario", "events", "relations", "algorithm", units]].dropna().copy()
            points["scenario"] = points["scenario"].map(lambda name: tr(f"{name}.json"))
            colors = alt.Scale(domain=["dfs", "tarjan", "detector", "greedy", "branch_and_bound"],
                               range=[CYCLE, TRAVEL, PREREQUISITE, "#a34b17", "#a33260"])
            chart = alt.Chart(points).mark_circle(size=105, opacity=0.8, stroke="white", strokeWidth=1).encode(
                x=alt.X("events:Q", title=tr("Events"), axis=alt.Axis(format="d", tickMinStep=1)),
                y=alt.Y(f"{units}:Q", title=tr(metric)),
                color=alt.Color("algorithm:N", title=tr("Algorithm"), scale=colors),
                tooltip=[
                    alt.Tooltip("scenario:N", title=tr("scenario")),
                    alt.Tooltip("algorithm:N", title=tr("Algorithm")),
                    alt.Tooltip("events:Q", title=tr("Events"), format="d"),
                    alt.Tooltip("relations:Q", title=tr("Relations"), format="d"),
                    alt.Tooltip(f"{units}:Q", title=tr(metric), format=".3f"),
                ],
            ).properties(height=320)
            st.altair_chart(chart)
            columns = ["scenario", "algorithm", "events", "relations", "runtime_ms", *memory_columns]
            details = ("correct_trials", "correctly_detected_paradoxes_median", "false_positive_paradoxes_median",
                       "missed_paradoxes_median") if suite == "detection" else (
                           "cost_median", "proven_trials", "candidates_explored_median",
                           "alternatives_explored_median", "statuses")
            columns.extend(column for column in details if column in filtered)
            shown = filtered[columns]
            st.dataframe(localized_table(shown), hide_index=True)
            st.download_button(tr("Download filtered results"), shown.to_csv(index=False),
                               f"{suite}-performance.csv", "text/csv")
        names = ("detection_scaling", "paired_detector_runtime")
        show_reference_figures(reference, names)
        if suite == "detection":
            show_final_measurements("detection")
        show_extended_scaling()
    st.caption(tr("Python peak shows allocations during a traced replay in KiB. "
                  "Resident peak, when available, shows the isolated worker high-water mark in MiB, including startup and input."))


def select_scenario(upload, edited, use_edited, *, show_picker):
    if use_edited:
        content, name = edited, "Edited scenario"
    elif upload is not None:
        content, name = upload.getvalue(), upload.name
    else:
        examples = Path(__file__).parent / "data" / "examples"
        names = sorted(path.name for path in examples.glob("*.json"))
        if not names:
            raise ValueError("No example scenarios are available")
        current = st.session_state.get("selected-example")
        name = current if current in names else names[0]
        if show_picker:
            if "example-widget" not in st.session_state:
                st.session_state["example-widget"] = name
            name = st.selectbox(tr("Illustrative scenario"), names, key="example-widget", format_func=formatter())
            st.session_state["selected-example"] = name
        content = (examples / name).read_bytes()
    return parse_scenario(content), sha256(content).hexdigest(), name


def open_demo(filename):
    st.session_state.update(workspace="Paradox Detection", **{
        "selected-example": filename, "example-widget": filename, "use-edited-scenario": False,
        "upload-revision": st.session_state.get("upload-revision", 0) + 1,
    })


def start_draft():
    st.session_state["workspace"] = "Graph Builder"
    if "scenario-draft" not in st.session_state:
        # Streamlit can rerun app.py while an older editor module stays loaded.
        factory = getattr(scenario_editor, "new_scenario_draft", None)
        st.session_state["scenario-draft"] = factory() if factory else {
            "schema_version": 1, "description": "Untitled scenario", "events": [], "relations": [],
        }
        st.session_state["editor-revision"] = 1


def show_dashboard(scenario, key, name):
    if scenario:
        st.subheader(tr("Active scenario · {name}", name=tr(name)))
        st.write(tr(scenario.description))
        graph = scenario.graph
        events, relations, travel = st.columns(3)
        events.metric(tr("Events"), len(graph))
        relations.metric(tr("Relations"), graph.number_of_edges())
        travel.metric(tr("Trip records"), len(graph.graph.get("travel_actions", {})) +
                      sum(data.get("kind") == "time_travel" and not data.get("travel_action_id")
                          for _, _, data in graph.edges(data=True)))

    create, analyze, repair_button = st.columns(3)
    create.button(tr("Continue scenario draft" if "scenario-draft" in st.session_state else "Create a scenario"),
                  on_click=start_draft)
    analyze.button(tr("Analyze active scenario"), disabled=scenario is None,
                   on_click=lambda: st.session_state.update(workspace="Paradox Detection"))
    repair_button.button(tr("Repair active scenario"), disabled=scenario is None,
                         on_click=lambda: st.session_state.update(workspace="Timeline Repair"))

    st.subheader(tr("Demonstration scenarios"))
    for panel, (title, filename, description) in zip(st.columns(4), (
        ("Grandfather Paradox", "grandfather_paradox.json", "Inspect the conflict between birth and ancestry."),
        ("Consistent Loop", "consistent_loop.json", "Follow a cycle that satisfies the declared rules."),
        ("Repair Trade-off", "repair_tradeoff.json", "Compare Greedy and Branch-and-Bound costs."),
        ("Overlapping trips", "overlapping_trips.json", "Follow two paths through a shared archive event."),
    ), strict=True):
        with panel:
            st.button(tr(title), on_click=open_demo, args=(filename,))
            st.caption(tr(description))

    if scenario is None:
        return
    current_key, detection = st.session_state.get("measured-detection", (None, None))
    saved = st.session_state.get("latest-repair")
    repair = saved if saved and saved[0] == key else None
    if current_key != key and repair:
        _, result, _, _, _, detection_metrics = repair
        detection = result.initial_report, detection_metrics
        current_key = key
    st.subheader(tr("Latest results for this scenario"))
    if current_key == key and detection:
        report, metrics = detection
        cycles, violations = st.columns(2)
        cycles.metric(tr("Cycle witnesses"), len(report.cycles))
        violations.metric(tr("Violations"), len(report.violations))
        st.download_button(tr("Download detection report"), scenario_report(scenario, report, metrics),
                           "detection-report.json", "application/json")
    else:
        st.caption(tr("Analyze this scenario to see its consistency results."))
    if repair:
        _, result, _, measurement, configuration, detection_metrics = repair
        algorithm = REPAIR_LABELS[configuration["method"]]
        st.write(f"**{algorithm}** · {tr(result.status.value.replace('_', ' '))}")
        alternatives, cost = st.columns(2)
        alternatives.metric(tr("Alternatives explored"), result.metrics.alternatives_explored)
        cost.metric(tr("Best repair cost"), str(result.best.total_cost) if result.best else "—")
        if result.best:
            st.caption(tr("Minimum cost proven." if result.minimum_cost_proven else "Minimum cost remains unproven."))
        st.download_button(tr("Download repair report"), scenario_report(
            scenario, result.initial_report, detection_metrics, repair=result,
            configuration=configuration, measurement=measurement), "repair-report.json", "application/json")


st.set_page_config(page_title="Time Travel Lab", page_icon="⏳", layout="wide")
st.sidebar.title("Time Travel Lab")
st.sidebar.selectbox("Gjuha / Language", ["en", "sq"], format_func={"en": "English", "sq": "Shqip"}.__getitem__,
                     key="ui-language")
section = st.sidebar.radio(tr("Workspace"), ["Dashboard", "Graph Builder", "Paradox Detection",
                                        "Timeline Repair", "Algorithm Comparison", "Performance Analysis"],
                           key="workspace", format_func=formatter())
with st.sidebar.expander(tr("Import a custom scenario")):
    upload = st.file_uploader(tr("Custom timeline (JSON)"), type=["json"],
                              key=f"scenario-upload-{st.session_state.get('upload-revision', 0)}")
edited = st.session_state.get("edited-scenario")
use_edited = edited is not None and st.sidebar.checkbox(tr("Use edited scenario"), key="use-edited-scenario")
st.title(tr(section))
st.caption(tr("Endri Sojeva · Time Travel Paradox Detection and Timeline Optimization"))
if section in ("Dashboard", "Graph Builder", "Paradox Detection", "Timeline Repair"):
    try:
        scenario, scenario_key, name = select_scenario(upload, edited, use_edited, show_picker=section != "Dashboard")
        if use_edited:
            st.caption(tr("Using the saved editor scenario."))
        elif upload is not None:
            st.caption(tr("Uploaded timeline: {name}", name=name))
    except (ValueError, OSError, RecursionError) as error:
        st.error(tr("Cannot load timeline: {error}", error=input_error(error)))
        if section == "Graph Builder":
            scenario_editor.show_editor(None)
        elif section == "Dashboard":
            show_dashboard(None, None, None)
        st.stop()
    if section == "Dashboard":
        show_dashboard(scenario, scenario_key, name)
        st.stop()
    graph = scenario.graph
    st.write(tr(scenario.description))
    st.caption(tr("{events} events · {relations} causal relations",
                  events=graph.number_of_nodes(), relations=graph.number_of_edges()))
    style = st.radio(tr("Graph layout"), ["Chronological", "Causal structure"], horizontal=True,
                     format_func=formatter(), key="graph-layout")
    chronological = style == "Chronological"
    if section == "Timeline Repair":
        show_repair(scenario, scenario_key, chronological)
    elif section == "Graph Builder":
        shown, = graph_scope(graph, None)
        show_graph(shown, layout=layout_timeline(shown, chronological=chronological),
                   protected=scenario.data.get("protected_events", []))
        show_event_details(shown)
        show_interventions(graph)
        st.json(scenario.data, expanded=False)
        scenario_editor.show_editor(scenario)
    else:
        show_detection(scenario, scenario_key, chronological)
else:
    if section == "Algorithm Comparison":
        traversal, repair, reference = st.tabs([tr("Graph traversal"), tr("Repair"),
                                               tr("Published reference measurements")])
        with traversal:
            show_live_comparison(upload, edited, use_edited)
        with repair:
            show_final_measurements("repair")
        with reference:
            show_benchmarks(section)
    else:
        show_benchmarks(section)
