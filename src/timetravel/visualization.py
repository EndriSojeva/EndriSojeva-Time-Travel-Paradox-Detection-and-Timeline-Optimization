"""Timeline layouts and semantic styling for Streamlit and notebooks."""

from collections import defaultdict
from dataclasses import dataclass
from textwrap import wrap

import matplotlib.pyplot as plt
import networkx as nx
from matplotlib.lines import Line2D

from .models import RelationKind


@dataclass(frozen=True)
class TimelineLayout:
    positions: dict
    xlim: tuple[float, float]
    ylim: tuple[float, float]
    timestamps: tuple = ()
    chronological: bool = True

    def for_graph(self, graph):
        return {node: self.positions[(node, data["time"] if self.chronological else None)]
                for node, data in graph.nodes(data=True)}


def layout_timeline(graph: nx.DiGraph, *others: nx.DiGraph, chronological=True) -> TimelineLayout:
    """Lay out one or more versions together so unchanged events stay in place."""
    graphs = (graph, *others)
    if not chronological or any("time" not in data for item in graphs for _, data in item.nodes(data=True)):
        combined = nx.compose_all(graphs)
        coordinates = nx.spring_layout(combined, seed=42)
        positions = {(node, None): tuple(point) for node, point in coordinates.items()}
        return TimelineLayout(positions, (-1.35, 1.35), (-1.3, 1.45), chronological=False)

    event_times = defaultdict(set)
    for item in graphs:
        for node, data in item.nodes(data=True):
            event_times[node].add(data["time"])
    times = tuple(sorted({time for group in event_times.values() for time in group}))
    columns = {time: i for i, time in enumerate(times)}
    occupied = defaultdict(set)
    positions = {}
    for node in sorted(event_times, key=lambda event: (min(event_times[event]), str(event))):
        group = event_times[node]
        unavailable = set().union(*(occupied[time] for time in group))
        lane = 0
        while lane in unavailable:
            lane += 1
        for time in group:
            occupied[time].add(lane)
            positions[node, time] = (columns[time], -lane)
    lowest = min((y for _, y in positions.values()), default=0)
    return TimelineLayout(positions, (-0.75, max(len(times) - 1, 0) + 0.75), (lowest - 0.55, 0.7), times)


def conflict_subgraph(graph, problem_nodes, evidence_edges=()):
    """Show implicated events and real relations between them, without changing the graph."""
    selected = set(problem_nodes)
    selected.update(node for edge in evidence_edges for node in edge)
    return graph.subgraph(selected)


def _edge_groups(graph, cycle_edges, positions, chronological):
    groups = defaultdict(list)
    for source, target, data in graph.edges(data=True):
        travel = data.get("kind") == RelationKind.TIME_TRAVEL
        reverse = graph.get_edge_data(target, source)
        reciprocal = reverse is not None and reverse.get("kind") == data.get("kind") and source != target
        skips_column = chronological and abs(positions[source][0] - positions[target][0]) > 1
        radius = 0.28 if travel else (0.17 if reciprocal or skips_column else 0)
        groups[travel, (source, target) in cycle_edges, radius].append((source, target))
    return groups


def _format_axes(axis, layout):
    axis.set(xlim=layout.xlim, ylim=layout.ylim)
    if not layout.chronological:
        axis.set_axis_off()
        return
    times = layout.timestamps
    ticks = list(range(len(times))) if len(times) <= 8 else [round(i * (len(times) - 1) / 7) for i in range(8)]
    axis.set_xticks(ticks, [str(times[i]) for i in ticks])
    axis.tick_params(axis="x", bottom=True, labelbottom=True, colors="#42526a", labelsize=9, length=4)
    axis.set_yticks([])
    axis.grid(axis="x", linestyle=":", color="#cbd5e1", zorder=0)
    for name, spine in axis.spines.items():
        spine.set_visible(name == "bottom")
        spine.set_color("#a5b4c7")
    axis.set_xlabel("Time · evenly spaced timestamps", color="#42526a", labelpad=8)


def draw_timeline(graph: nx.DiGraph, *, problem_nodes=(), cycle_edges=(), layout=None,
                  protected_nodes=(), changed_nodes=(), removed_nodes=(),
                  evidence_edges=(), prerequisites=()):
    """Render the graph with distinct encodings for travel, cycles, and conflicts."""
    layout = layout if layout is not None else layout_timeline(graph)
    positions = layout.for_graph(graph)
    problems = set(problem_nodes) & graph.nodes
    protected = set(protected_nodes) & graph.nodes
    changed = set(changed_nodes) & graph.nodes
    removed = set(removed_nodes) & graph.nodes
    loops = set(cycle_edges)
    height = min(7.0, max(3.5, (layout.ylim[1] - layout.ylim[0]) * 0.52 + 2.4))
    figure, axis = plt.subplots(figsize=(9, height), facecolor="white")
    figure.subplots_adjust(left=0.06, right=0.94, top=0.73, bottom=0.19)
    axis.set_facecolor("#f8fafc")

    edge_groups = _edge_groups(graph, loops, positions, layout.chronological)
    event_count = len({node for node, _ in layout.positions})
    dense = event_count > 16 or layout.ylim[1] - layout.ylim[0] > 11
    marker_size = 330 if not dense else 100
    legend = []
    for (travel, witness, radius), edges in edge_groups.items():
        nx.draw_networkx_edges(graph, positions, ax=axis, edgelist=edges, node_size=marker_size,
                               edge_color="#6d28a7" if travel else "#556680",
                               style="dashed" if travel else "solid", width=2.6 if witness else 1.4,
                               arrows=True, arrowstyle="-|>", arrowsize=15, connectionstyle=f"arc3,rad={radius}")
    if any(not travel for travel, _, _ in edge_groups):
        legend.append(Line2D([], [], color="#556680", label="Causal relation"))
    if any(travel for travel, _, _ in edge_groups):
        legend.append(Line2D([], [], color="#6d28a7", linestyle="--", label="Time travel"))
    if any(witness for _, witness, _ in edge_groups):
        legend.append(Line2D([], [], color="#556680", linewidth=2.6, label="Cycle witness (thick)"))

    for edges, color, style, radius, label in (
        ([(a, b) for a, b in evidence_edges if graph.has_edge(a, b)],
         "#bd382f", "solid", -0.18, "Selected graph relation"),
        ([(a, b) for a, b in prerequisites if a in positions and b in positions],
         "#1c6d60", "dotted", 0.32, "Declared prerequisite"),
    ):
        if edges:
            nx.draw_networkx_edges(graph, positions, ax=axis, edgelist=edges, node_size=marker_size,
                                   edge_color=color, style=style, width=2.4, arrows=True,
                                   arrowstyle="-|>", arrowsize=15, connectionstyle=f"arc3,rad={radius}")
            legend.append(Line2D([], [], color=color, linestyle=style, label=label))

    if graph:
        node_groups = defaultdict(list)
        for node in graph:
            shape = "s" if node in protected else "X" if node in removed else "D" if node in changed else "o"
            node_groups[shape].append(node)
        fills = {"s": "#e8e0fa", "X": "#ede9e3", "D": "#d0f4e5", "o": "#dbeafe"}
        for shape, nodes in node_groups.items():
            nx.draw_networkx_nodes(graph, positions, ax=axis, nodelist=nodes, node_size=marker_size,
                                   node_shape=shape, node_color=[fills[shape]] * len(nodes),
                                   edgecolors=["#bd382f" if node in problems else "#316499" for node in nodes],
                                   linewidths=[2.5 if node in problems else 1.3 for node in nodes])
        for shape, label in (("o", "Event"), ("s", "Protected"), ("D", "Edited"), ("X", "Removed by repair")):
            if shape in node_groups:
                legend.append(Line2D([], [], linestyle="none", marker=shape, markerfacecolor=fills[shape],
                                     markeredgecolor="#316499", label=label))
        for node, data in graph.nodes(data=True):
            if dense and (node not in problems or len(problems) > 12):
                continue
            label = " ".join(str(data.get("label", node)).split())
            short = "\n".join(wrap(label, width=18, max_lines=2, placeholder="…"))
            x, _ = positions[node]
            above = not layout.chronological or (len(layout.timestamps) > 6 and x % 2 == 1)
            axis.annotate(short, positions[node], xytext=(0, 12 if above else -12), textcoords="offset points",
                          ha="center", va="bottom" if above else "top", fontsize=9, color="#152744", parse_math=False,
                          bbox={"facecolor": "#f8fafc", "edgecolor": "none", "alpha": 0.9, "pad": 1.0})
    else:
        axis.text(0.5, 0.46, "No events in this view", transform=axis.transAxes, ha="center", color="#556680")
    if problems:
        legend.append(Line2D([], [], linestyle="none", marker="o", markerfacecolor="#fff0eb",
                             markeredgecolor="#bd382f", markeredgewidth=2, label="Conflict event"))
    if legend:
        axis.legend(handles=legend, loc="lower left", bbox_to_anchor=(0, 1.015),
                    ncol=3, frameon=False, fontsize=8, borderaxespad=0)
    _format_axes(axis, layout)
    return figure


def draw_search_tree(trace):
    """Draw the recorded exact-search prefix, indexed in the adjacent details table."""
    children = defaultdict(list)
    for node in trace.nodes:
        if node.path:
            children[node.path[:-1]].append(node.path)
    positions = {}
    next_leaf = 0

    def place(path):
        nonlocal next_leaf
        descendants = children[path]
        if descendants:
            slots = [place(child) for child in descendants]
            x = (slots[0] + slots[-1]) / 2
        else:
            x = next_leaf
            next_leaf += 1
        positions[path] = x, -len(path)
        return x

    place(())
    depth = max(map(len, positions))
    figure, axis = plt.subplots(figsize=(min(14, max(5, 0.55 * next_leaf)), min(12, 2.8 + depth * 0.65)),
                               layout="constrained")
    styles = {"queued": ("#bcc9dc", "o"), "explored": ("#2463a8", "o"),
              "pruned": ("#a86111", "X"), "invalid": ("#892d44", "X"),
              "dead end": ("#64748b", "X"), "solution": ("#16735d", "D"),
              "best": ("#126b3b", "*"), "limit": ("#8d38ad", "s")}
    labels = {}
    for index, node in enumerate(trace.nodes, 1):
        x, y = positions[node.path]
        if node.path:
            parent_x, parent_y = positions[node.path[:-1]]
            axis.plot((parent_x, x), (parent_y, y), color="#9aaabd", linewidth=1, zorder=1)
        status = "best" if node.path == trace.best_path and node.status == "solution" else node.status
        color, marker = styles[status]
        label = "Best solution" if status == "best" else status.capitalize()
        labels[label] = Line2D([], [], linestyle="none", marker=marker, color=color, label=label)
        axis.scatter(x, y, c=color, marker=marker, s=180 if status == "best" else 100, zorder=2)
        axis.annotate(str(index), (x, y), xytext=(0, -9), textcoords="offset points",
                      ha="center", va="top", fontsize=8, color="#152744", zorder=3)
    axis.set(xlim=(-0.7, next_leaf - 0.3), ylim=(-depth - 0.5, 0.55), title="Branch-and-Bound search trace")
    axis.axis("off")
    axis.legend(handles=list(labels.values()), loc="upper center", bbox_to_anchor=(0.5, 0),
                ncols=min(4, len(labels)), frameon=False, fontsize=8)
    return figure
