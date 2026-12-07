"""Timeline layouts and semantic styling for Streamlit and notebooks."""

from collections import defaultdict
from dataclasses import dataclass
from textwrap import wrap

import matplotlib.pyplot as plt
import networkx as nx
from matplotlib.lines import Line2D

from .models import RelationKind


PAPER = "#ffffff"
PANEL = "#f6f8fc"
INK = "#162b45"
MUTED = "#486079"
GRID = "#d4dfec"
CAUSAL = "#56718f"
TRAVEL = "#7134a5"
CYCLE = "#124f80"
CONFLICT = "#b92f45"
PREREQUISITE = "#087e78"


@dataclass(frozen=True)
class TimelineLayout:
    positions: dict
    xlim: tuple[float, float]
    ylim: tuple[float, float]
    timestamps: tuple = ()
    chronological: bool = True
    shared: bool = False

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
        return TimelineLayout(positions, (-1.35, 1.35), (-1.3, 1.45),
                              chronological=False, shared=bool(others))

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
    return TimelineLayout(positions, (-0.75, max(len(times) - 1, 0) + 0.75),
                          (lowest - 0.75, 0.95 - lowest * 0.22), times, shared=bool(others))


def conflict_subgraph(graph, problem_nodes, evidence_edges=()):
    """Show implicated events and real relations between them, without changing the graph."""
    selected = set(problem_nodes)
    selected.update(node for edge in evidence_edges for node in edge)
    return graph.subgraph(selected)


def _edge_groups(graph, cycle_edges, evidence_edges, positions, chronological):
    groups = defaultdict(list)
    for source, target, data in graph.edges(data=True):
        travel = data.get("kind") == RelationKind.TIME_TRAVEL
        reverse = graph.get_edge_data(target, source)
        reciprocal = reverse is not None and reverse.get("kind") == data.get("kind") and source != target
        skips_column = chronological and abs(positions[source][0] - positions[target][0]) > 1
        radius = 0
        if travel:
            radius = 0.32
        elif reciprocal:
            radius = 0.2
        elif skips_column:
            radius = -0.10
        groups[travel, (source, target) in cycle_edges, (source, target) in evidence_edges, radius].append(
            (source, target))
    return groups


def _format_axes(axis, layout, translate):
    axis.set(xlim=layout.xlim, ylim=layout.ylim)
    if not layout.chronological:
        axis.set_axis_off()
        return
    times = layout.timestamps
    ticks = list(range(len(times))) if len(times) <= 8 else [round(i * (len(times) - 1) / 7) for i in range(8)]
    for start in range(0, len(times), 2):
        axis.axvspan(start - 0.5, start + 0.5, color=PAPER, alpha=0.65, linewidth=0, zorder=0)
    for column in range(len(times)):
        axis.axvline(column, color=GRID, linewidth=0.65, linestyle=(0, (1, 4)), zorder=0.5)
    axis.set_xticks(ticks, [str(times[i]) for i in ticks])
    axis.tick_params(axis="x", bottom=True, labelbottom=True, colors=MUTED, labelsize=10, length=4, pad=7)
    axis.set_yticks([])
    for name, spine in axis.spines.items():
        spine.set_visible(name == "bottom")
        spine.set_color(GRID)
    axis.set_xlabel(translate("Time · evenly spaced timestamps"), color=MUTED, labelpad=8, fontsize=10)


def draw_timeline(graph: nx.DiGraph, *, problem_nodes=(), cycle_edges=(), layout=None,
                  protected_nodes=(), changed_nodes=(), removed_nodes=(),
                  evidence_edges=(), prerequisites=(), translate=str):
    """Render the graph with distinct encodings for travel, cycles, and conflicts."""
    layout = layout if layout is not None else layout_timeline(graph)
    positions = layout.for_graph(graph)
    problems = set(problem_nodes) & graph.nodes
    protected = set(protected_nodes) & graph.nodes
    changed = set(changed_nodes) & graph.nodes
    removed = set(removed_nodes) & graph.nodes
    loops = set(cycle_edges)
    event_count = len({node for node, _ in layout.positions})
    dense = event_count > 16 or layout.ylim[1] - layout.ylim[0] > 11
    height = min(11, max(3.4, (layout.ylim[1] - layout.ylim[0]) * 0.58 + 2.1))
    figure, axis = plt.subplots(figsize=(10, height), facecolor=PAPER)
    axis.set_facecolor(PANEL)
    marker_size = 290 if not dense else 105
    handles = {}
    edge_groups = _edge_groups(graph, loops, set(evidence_edges), positions, layout.chronological)
    for (travel, witness, evidence, radius), edges in sorted(edge_groups.items(), key=lambda item: item[0][1:3]):
        color = CONFLICT if evidence else TRAVEL if travel else CYCLE if witness else CAUSAL
        style = (0, (5, 3)) if travel else "solid"
        width = 2.8 if evidence or witness else 1.35
        for arrow in nx.draw_networkx_edges(
            graph, positions, ax=axis, edgelist=edges, node_size=marker_size, edge_color=color,
            style=style, width=width, arrows=True, arrowstyle="-|>", arrowsize=14 if not dense else 10,
            connectionstyle=f"arc3,rad={radius}", min_target_margin=7,
        ):
            arrow.set_zorder(2 if evidence or witness else 1)
        if evidence:
            handles["Selected graph relation"] = Line2D([], [], color=CONFLICT, linewidth=2.8)
        if witness:
            handles["Cycle witness (thick)"] = Line2D([], [], color=CYCLE, linewidth=2.8)
        relation, base = ("Time travel", TRAVEL) if travel else ("Causal relation", CAUSAL)
        handles[relation] = Line2D([], [], color=base, linestyle=style, linewidth=1.8)

    declared = [(a, b) for a, b in prerequisites if a in positions and b in positions]
    if declared:
        for arrow in nx.draw_networkx_edges(
            graph, positions, ax=axis, edgelist=declared, node_size=marker_size,
            edge_color=PREREQUISITE, style="dotted", width=2.5, arrows=True, arrowstyle="-|>",
            arrowsize=14, connectionstyle="arc3,rad=0.29", min_target_margin=7,
        ):
            arrow.set_zorder(2.5)
        handles["Declared prerequisite"] = Line2D([], [], color=PREREQUISITE, linestyle=":", linewidth=2.5)

    if graph:
        node_groups = defaultdict(list)
        for node in graph:
            shape = "s" if node in protected else "X" if node in removed else "D" if node in changed else "o"
            node_groups[shape].append(node)
        fills = {"s": "#ede6fa", "X": "#e7eaf0", "D": "#c9f2eb", "o": "#dceafb"}
        outlines = {"s": TRAVEL, "X": "#59677a", "D": PREREQUISITE, "o": CYCLE}
        for shape, nodes in node_groups.items():
            nx.draw_networkx_nodes(graph, positions, ax=axis, nodelist=nodes, node_size=marker_size,
                                   node_shape=shape,
                                   node_color=["#ffe4e8" if node in problems else fills[shape] for node in nodes],
                                   edgecolors=[CONFLICT if node in problems else outlines[shape] for node in nodes],
                                   linewidths=[2.2 if node in problems else 1.45 for node in nodes]).set_zorder(3)
        for shape, label in (("s", "Protected"), ("D", "Edited"), ("X", "Removed by repair")):
            if shape in node_groups:
                handles[label] = Line2D([], [], linestyle="none", marker=shape, markerfacecolor=fills[shape],
                                        markeredgecolor=outlines[shape])
        compact = dense or len(layout.timestamps) > 12
        label_width = min(22, max(11, 82 // max(1, len(layout.timestamps))))
        label_lines = 3 if 0 < len(layout.timestamps) <= 5 else 2
        emphasis = problems | changed | protected | removed
        for node, data in graph.nodes(data=True):
            if compact and not layout.chronological and node not in emphasis:
                continue
            label = str(node) if compact else translate(str(data.get("label", node)))
            short = "\n".join(wrap(" ".join(label.split()), width=7 if compact else label_width,
                                  max_lines=1 if compact else label_lines, placeholder="…"))
            x, _ = positions[node]
            offset = 9 if compact else 13
            stagger = layout.chronological and len(layout.timestamps) > 6
            if stagger and x % 2:
                offset += 12 if compact else 15
            axis.annotate(short, positions[node], xytext=(0, -offset), textcoords="offset points",
                          ha="center", va="top", fontsize=8 if compact else 9.5, fontweight="bold",
                          color=CONFLICT if node in problems else INK, parse_math=False, zorder=4,
                          bbox=dict(boxstyle="round,pad=0.24", facecolor=PAPER, edgecolor="none", alpha=0.94))
    else:
        axis.text(0.5, 0.5, translate("No events in this view"), transform=axis.transAxes, ha="center", color=MUTED)
    if problems:
        handles["Conflict event"] = Line2D([], [], linestyle="none", marker="o", markerfacecolor="#ffe4e8",
                                           markeredgecolor=CONFLICT, markeredgewidth=2)
    labels = ("Causal relation", "Time travel", "Cycle witness (thick)", "Selected graph relation",
              "Declared prerequisite", "Conflict event", "Protected", "Edited", "Removed by repair")
    legend = [handles[label] for label in labels if label in handles]
    columns = 4 if len(legend) <= 4 else 3
    if legend:
        axis.legend(legend, [translate(label) for label in labels if label in handles], loc="lower left",
                    bbox_to_anchor=(0, 1.035), ncols=columns, frameon=False, fontsize=9, labelcolor=INK,
                    handlelength=2.2, columnspacing=1.6, borderaxespad=0)
    rows = (len(legend) + columns - 1) // columns
    margin = 0.95 if layout.shared else 0.25 + 0.23 * rows
    figure.subplots_adjust(left=0.055, right=0.945, top=1 - margin / height, bottom=0.64 / height)
    _format_axes(axis, layout, translate)
    return figure


def draw_search_tree(trace, *, translate=str):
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
    width, height = min(14, max(7.5, 0.62 * next_leaf)), min(12, 2.05 + depth * 0.66)
    figure, axis = plt.subplots(figsize=(width, height), facecolor=PAPER, layout="constrained")
    styles = {"queued": ("#617692", "o"), "explored": (CYCLE, "o"),
              "pruned": ("#9a481b", "X"), "invalid": (CONFLICT, "X"),
              "dead end": ("#46556a", "X"), "solution": (PREREQUISITE, "D"),
              "best": ("#08724f", "*"), "limit": (TRAVEL, "s")}
    labels = {}
    for level in range(0, depth + 1, 2):
        axis.axhspan(-level - 0.42, -level + 0.42, color=PANEL, linewidth=0, zorder=0)
    for index, node in enumerate(trace.nodes, 1):
        x, y = positions[node.path]
        if node.path:
            parent_x, parent_y = positions[node.path[:-1]]
            split = (parent_y + y) / 2
            axis.plot((parent_x, parent_x, x, x), (parent_y, split, split, y),
                      color="#a5b6cb", linewidth=1.15, zorder=1)
        status = "best" if node.path == trace.best_path and node.status == "solution" else node.status
        color, marker = styles[status]
        label = translate("Best solution" if status == "best" else status.capitalize())
        labels[label] = Line2D([], [], linestyle="none", marker=marker, color=color, label=label)
        axis.scatter(x, y, c=color, marker=marker, s=235 if status == "best" else 130,
                     edgecolors=PAPER, linewidths=1, zorder=2)
        axis.annotate(str(index), (x, y), xytext=(0, -11), textcoords="offset points",
                      ha="center", va="top", fontsize=9, fontweight="bold", color=INK, zorder=3)
    axis.set(xlim=(-0.65, next_leaf - 0.35), ylim=(-depth - 0.78, 0.55))
    axis.set_title(translate("Branch-and-Bound search trace"), loc="left", color=INK,
                   fontsize=13, fontweight="bold", pad=12)
    axis.axis("off")
    if labels:
        axis.legend(handles=list(labels.values()), loc="upper left", bbox_to_anchor=(0, -0.015),
                    ncols=min(4, len(labels)), frameon=False, fontsize=9, labelcolor=INK)
    return figure
