"""Combine structural cycle evidence with a configurable consistency report."""

from collections import defaultdict
from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from itertools import pairwise

import networkx as nx

from .algorithms.dfs import find_cycle
from .algorithms.tarjan import strongly_connected_components
from .constraints import DEFAULT_CONSTRAINTS, ConstraintKind, ConstraintViolation, ExclusiveState, TimelineConstraint
from .graph import get_event, relation_kind
from .models import CausalRelation, RelationKind
from .operations import TravelStatus


@dataclass(frozen=True)
class CycleWitness:
    event_ids: tuple[Hashable, ...]  # Closed path: the first event is repeated at the end.

    @property
    def relations(self) -> tuple[tuple[Hashable, Hashable], ...]:
        return tuple(pairwise(self.event_ids))


@dataclass(frozen=True)
class DetectionReport:
    components: tuple[tuple[Hashable, ...], ...]
    cyclic_components: tuple[tuple[Hashable, ...], ...]
    cycles: tuple[CycleWitness, ...]
    violations: tuple[ConstraintViolation, ...]

    @property
    def consistent(self) -> bool:
        return not self.violations

    @property
    def logical_violations(self) -> tuple[ConstraintViolation, ...]:
        return tuple(item for item in self.violations if item.kind == ConstraintKind.LOGICAL)

    @property
    def causal_violations(self) -> tuple[ConstraintViolation, ...]:
        return tuple(item for item in self.violations if item.kind == ConstraintKind.CAUSAL)


@dataclass(frozen=True)
class TripEvidence:
    action_id: str | None
    departure: str
    arrival: str
    cyclic_component: int | None
    cycle: CycleWitness | None
    route_violations: tuple[int, ...]
    intervention_violations: tuple[int, ...]


def explain_travel(graph: nx.DiGraph, report: DetectionReport) -> tuple[TripEvidence, ...]:
    """Derive per-trip evidence on demand for the inspected graph and report."""
    trips = [(action.id, *action.endpoints) for action in graph.graph.get("travel_actions", {}).values()
             if action.status == TravelStatus.ACTIVE and action.endpoints is not None]
    trips.extend((None, a, b) for a, b, data in graph.edges(data=True)
                 if data.get("kind") == RelationKind.TIME_TRAVEL and data.get("travel_action_id") is None)
    if not trips:
        return ()

    component_of = {event: index for index, component in enumerate(report.cyclic_components, 1)
                    for event in component}
    by_edge = defaultdict(set)
    by_event = defaultdict(set)
    for number, item in enumerate(report.violations, 1):
        for edge in item.relations:
            by_edge[edge].add(number)
        if item.prerequisite:
            by_edge[item.prerequisite].add(number)
        for event in item.event_ids:
            by_event[event].add(number)
    by_intervention = defaultdict(set)
    for effect in graph.graph.get("interventions", ()):
        if effect.event_id in graph:
            by_intervention[effect.travel_action_id].update(by_event[effect.event_id])

    evidence = []
    for action_id, departure, arrival in trips:
        edge = (departure, arrival)
        related = set(by_edge[edge])
        component = component_of.get(departure)
        link = graph.get_edge_data(*edge)
        if (component is not None and component_of.get(arrival) == component
                and link is not None and link.get("travel_action_id") == action_id):
            # The return path stays in the same SCC and need not enumerate cycles.
            cycle = CycleWitness((departure, *nx.shortest_path(graph, arrival, departure)))
            for relation in cycle.relations:
                related.update(by_edge[relation])
        else:
            component, cycle = None, None
        evidence.append(TripEvidence(action_id, departure, arrival, component, cycle,
                                     tuple(sorted(related)), tuple(sorted(by_intervention[action_id]))))
    return tuple(evidence)


def detect_paradoxes(graph: nx.DiGraph,
                      constraints: Sequence[TimelineConstraint] | None = None) -> DetectionReport:
    """Report one witness per cyclic SCC and all violations under the selected rules.

    Omit constraints for the defaults. An explicit empty sequence requests only
    structural analysis. The input graph is never modified by the built-in rules.
    """
    _validate(graph)
    components, cyclic_components, cycles = _structure(graph)
    return DetectionReport(components, cyclic_components, cycles, _violations(graph, constraints))


def _validate(graph: nx.DiGraph) -> None:
    if not isinstance(graph, nx.DiGraph) or graph.is_multigraph():
        raise TypeError("Expected a simple directed graph")
    for node in graph:
        if not {"time", "label"} <= graph.nodes[node].keys():
            raise ValueError(f"Timeline event {node!r} needs a time and label")
        get_event(graph, node)
    for source, target, data in graph.edges(data=True):
        relation_kind(graph, CausalRelation(source, target, data.get("modification_cost", 1.0), data.get("kind")))


def _structure(graph: nx.DiGraph) -> tuple:
    components = strongly_connected_components(graph)
    cyclic_components = tuple(component for component in components
                              if len(component) > 1 or graph.has_edge(component[0], component[0]))
    cycles = []
    for component in cyclic_components:
        path = find_cycle(graph, component)
        if path is None:
            raise RuntimeError("A cyclic component did not yield a cycle witness")
        cycles.append(CycleWitness(path))
    return components, cyclic_components, tuple(cycles)


def _violations(graph, constraints) -> tuple[ConstraintViolation, ...]:
    rules = DEFAULT_CONSTRAINTS if constraints is None else constraints
    return tuple(violation for rule in rules for violation in
                 (rule.evaluate_validated(graph) if type(rule) is ExclusiveState else rule.evaluate(graph)))


def _inspect_repair_candidate(graph, constraints) -> DetectionReport:
    """Only feasible built-in candidates can expose cycle evidence to callers."""
    _validate(graph)
    violations = _violations(graph, constraints)
    if violations:
        return DetectionReport((), (), (), violations)
    return DetectionReport(*_structure(graph), violations)
