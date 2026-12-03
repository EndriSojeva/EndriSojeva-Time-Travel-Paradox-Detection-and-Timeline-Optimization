"""Bounded diagnostic records from the exact repair search."""

from dataclasses import dataclass, replace
from fractions import Fraction


@dataclass(frozen=True)
class TraceNode:
    path: tuple[int, ...]
    action: str
    status: str
    lower_bound: Fraction | None
    upper_bound: Fraction | None
    reason: str = ""


@dataclass(frozen=True)
class SearchTrace:
    nodes: tuple[TraceNode, ...]
    truncated: bool
    best_path: tuple[int, ...] | None
    greedy_upper_bound: Fraction | None


class TraceRecorder:
    def __init__(self, capacity: int):
        self.capacity = capacity
        self.nodes: dict[tuple[int, ...], TraceNode] = {}
        self.truncated = False
        self.greedy_upper_bound = None

    def record(self, path, action, status, lower, upper, reason=""):
        if path in self.nodes or len(self.nodes) < self.capacity:
            self.nodes[path] = TraceNode(path, action, status, lower, upper, reason)
        else:
            self.truncated = True

    def has_room(self):
        if len(self.nodes) < self.capacity:
            return True
        self.truncated = True
        return False

    def update(self, path, status, upper, reason=""):
        node = self.nodes.get(path)
        if node is not None:
            self.nodes[path] = replace(node, status=status, upper_bound=upper, reason=reason)

    def finish(self, best_path):
        return SearchTrace(tuple(self.nodes.values()), self.truncated, best_path, self.greedy_upper_bound)
