"""Exact integer programming for order-independent event removals."""

from collections import defaultdict
from fractions import Fraction
from itertools import combinations_with_replacement
from time import monotonic

from ..constraints import DEFAULT_CONSTRAINTS, EventPreconditions, RequiredEvents
from ..graph import get_event
from ..models import EventStatus
from ..repair import EditKind, SearchContext, SearchState


def solve_removals(context: SearchContext, original: SearchState):
    graph = original.graph
    if (context.limits.max_alternatives != 1 or graph.number_of_edges()
            or graph.graph.get("travel_actions") or graph.graph.get("interventions")
            or graph.graph.get("intervention_baseline") or len(context.catalog) > 1_000
            or any(edit.kind != EditKind.REMOVE_EVENT for edit in context.catalog)):
        return None
    supported = tuple(map(type, DEFAULT_CONSTRAINTS))
    rules = context.constraints if context.constraints is not None else DEFAULT_CONSTRAINTS
    for rule in rules:
        if type(rule) in supported:
            continue
        if type(rule) is EventPreconditions and not rule.prerequisites:
            continue
        if type(rule) is RequiredEvents and not rule.event_ids:
            continue
        return None

    cheapest = {}
    for index, edit in enumerate(context.catalog):
        if edit.target in graph and edit.target not in context.protected:
            fee = get_event(graph, edit.target).modification_cost if edit.cost is None else edit.cost
            cost = Fraction(str(fee))
            if cost.denominator != 1:
                return None
            cheapest[edit.target] = min(cheapest.get(edit.target, (cost, index)), (cost, index))
    names = {event: column for column, event in enumerate(cheapest)}
    costs = [int(cost) for cost, _ in cheapest.values()]
    if sum(costs) > 1_000_000:
        return None
    if not context.time_available():
        return (), Fraction(0)

    assertions = defaultdict(lambda: defaultdict(set))
    for node in graph:
        event = get_event(graph, node)
        if event.status == EventStatus.OCCURRED:
            for fact in event.state_changes:
                assertions[event.time, fact.entity, fact.attribute][node].add(fact.value)
    covering_rows = set()
    for group in assertions.values():
        if len(group) > 450:
            return None
        for (a, left), (b, right) in combinations_with_replacement(group.items(), 2):
            if len(left | right) <= 1:
                continue
            columns = frozenset(names[node] for node in (a, b) if node in names)
            if not columns:
                return (), None
            covering_rows.add(tuple(sorted(columns)))
            if len(covering_rows) > 100_000:
                return None
    if not covering_rows:
        return None

    try:
        import numpy as np
        from scipy.optimize import Bounds, LinearConstraint, milp
        from scipy.sparse import csc_array
    except ImportError:
        return None
    rows, columns = zip(*((row, col) for row, group in enumerate(sorted(covering_rows)) for col in group), strict=True)
    matrix = csc_array((np.ones(len(rows)), (rows, columns)), shape=(len(covering_rows), len(costs)))
    remaining = context.limits.max_seconds - (monotonic() - context.started)
    if remaining <= 0:
        context.limit_reason = "time"
        return (), Fraction(0)
    result = milp(costs, integrality=np.ones(len(costs)), bounds=Bounds(0, 1),
                  constraints=LinearConstraint(matrix, 1, np.inf),
                  options={"mip_rel_gap": 0, "time_limit": remaining})
    # Trust a finished optimum only after the integral assignment, numeric bound
    # and the materialized project timeline agree. Other solver outcomes fall back.
    if result.status != 0 or result.x is None or result.mip_dual_bound is None:
        return None
    selected = np.rint(result.x).astype(int)
    cost = sum(fee for fee, chosen in zip(costs, selected, strict=True) if chosen)
    if (not np.isin(selected, (0, 1)).all() or not np.allclose(result.x, selected, atol=1e-7, rtol=0)
            or not (matrix @ selected >= 1).all() or abs(result.mip_dual_bound - cost) > 1e-6):
        return None

    state = original
    indices = [index for (_, index), chosen in zip(cheapest.values(), selected, strict=True) if chosen]
    for index in sorted(indices):
        if not context.can_attempt():
            return (), Fraction(cost)
        state = context.transition(state, index)
        if state is None:
            return ((), Fraction(cost)) if context.limit_reason else None
        if state.report.consistent:
            break
    if not state.report.consistent or state.cost != cost:
        return None
    return (state,), Fraction(cost)
