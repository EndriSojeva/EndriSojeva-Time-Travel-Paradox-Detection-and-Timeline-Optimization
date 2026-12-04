"""Iterative two-pass strongly connected component decomposition."""

from collections.abc import Hashable

import networkx as nx


def kosaraju_components(graph: nx.DiGraph) -> tuple[tuple[Hashable, ...], ...]:
    """Compute the partition using finish order and incoming adjacency."""
    if not isinstance(graph, nx.DiGraph) or graph.is_multigraph():
        raise TypeError("Expected a simple directed graph")
    seen = set()
    finished = []
    for root in graph:
        if root in seen:
            continue
        seen.add(root)
        frames = [(root, iter(graph.successors(root)))]
        while frames:
            node, outgoing = frames[-1]
            child = next(outgoing, None)
            if child is None:
                finished.append(node)
                frames.pop()
            elif child not in seen:
                seen.add(child)
                frames.append((child, iter(graph.successors(child))))

    seen.clear()
    components = []
    for root in reversed(finished):
        if root in seen:
            continue
        seen.add(root)
        pending = [root]
        members = []
        while pending:
            node = pending.pop()
            members.append(node)
            for parent in graph.predecessors(node):
                if parent not in seen:
                    seen.add(parent)
                    pending.append(parent)
        components.append(tuple(members))
    return tuple(components)
