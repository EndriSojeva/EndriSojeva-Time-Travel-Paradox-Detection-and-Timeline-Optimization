"""Best-first branch and bound over the finite repair catalog."""

from collections import defaultdict
from fractions import Fraction
from heapq import heappop, heappush

from ..graph import get_event
from ..repair import EditKind, SearchContext, SearchState
from .greedy import greedy


def _conflict_edit_fees(context: SearchContext, original: SearchState) -> dict:
    graph = original.graph
    if not context.state_only or graph.graph.get("interventions") or graph.graph.get("intervention_baseline"):
        return {}
    fees = defaultdict(list)
    for edit in context.catalog:
        if edit.kind in (EditKind.REMOVE_EVENT, EditKind.MODIFY_EVENT, EditKind.RESCHEDULE_EVENT):
            if edit.target not in context.protected:
                fees[edit.target].append(None if edit.cost is None else Fraction(str(edit.cost)))
    return fees


def _lower_bound(state: SearchState, event_edit_fees: dict) -> Fraction:
    # Without intervention replay, every exclusive-state conflict requires a first
    # direct edit to one of its events. That edit pays the current or fixed fee.
    # Disjoint event sets cannot share this first edit, so their minima can be added.
    bound = state.cost
    if not event_edit_fees:
        return bound
    conflicts = []
    for violation in state.report.logical_violations:
        if violation.rule != "exclusive_state":
            continue
        costs = []
        for event in violation.event_ids:
            options = event_edit_fees.get(event)
            if options:
                fee = state.graph.nodes[event].get("modification_cost")
                current = Fraction(str(get_event(state.graph, event).modification_cost if fee is None else fee))
                costs.append(min(current if fee is None else fee for fee in options))
        if costs:
            conflicts.append((min(costs), violation.event_ids))
    claimed = set()
    for fee, events in sorted(conflicts, key=lambda item: item[0], reverse=True):
        if claimed.isdisjoint(events):
            bound += fee
            claimed.update(events)
    return bound


def branch_and_bound(context: SearchContext, original: SearchState,
                     use_greedy_bound: bool) -> tuple[tuple[SearchState, ...], Fraction | None]:
    solutions: dict[tuple, SearchState] = {}
    capacity = context.limits.max_alternatives
    upper_bound = None
    trace = context.trace
    subtree_sizes = [0]
    if context.track_prefix_pruning:
        for remaining in range(1, len(context.catalog) + 1):
            subtree_sizes.append(remaining * (1 + subtree_sizes[-1]))

    def cut(state: SearchState, reason: str) -> None:
        metrics = context.metrics
        metrics.pruned += 1
        if reason == "bound":
            metrics.bound_pruned += 1
        else:
            metrics.dominance_pruned += 1
        if metrics.raw_prefix_descendants_pruned is not None and not state.report.consistent:
            metrics.raw_prefix_descendants_pruned += subtree_sizes[state.remaining.bit_count()]

    def offer(candidate: SearchState) -> None:
        nonlocal upper_bound
        previous = solutions.get(candidate.key)
        if previous is not None and previous.rank <= candidate.rank:
            return
        solutions[candidate.key] = candidate
        if len(solutions) >= capacity:
            worst = max(solutions.values(), key=lambda item: item.rank)
            if len(solutions) > capacity:
                del solutions[worst.key]
                worst = max(solutions.values(), key=lambda item: item.rank)
            upper_bound = worst.cost

    def beyond_bound(lower: Fraction) -> bool:
        return upper_bound is not None and lower > upper_bound

    def memo_key(state: SearchState) -> tuple:
        # Unknown extension rules may inspect audit history or graph insertion order.
        return state.key, state.remaining, () if state_only else state.path

    state_only = context.state_only
    preview = min(context.limits.max_candidates // 4, len(context.catalog) * 2)
    if use_greedy_bound and preview and original.remaining:
        incumbent = greedy(context, original, attempt_cap=preview)
        if incumbent is not None:
            offer(incumbent)
            if trace:
                trace.greedy_upper_bound = incumbent.cost

    event_fees = _conflict_edit_fees(context, original)
    root_bound = _lower_bound(original, event_fees)
    frontier = [(root_bound, original.rank, original)]
    interrupted_bound = None
    best_rank = {memo_key(original): original.rank}
    if trace:
        trace.record((), "Original timeline", "queued", root_bound, upper_bound)
        if context.limit_reason:
            trace.update((), "limit", upper_bound, context.limit_reason)
    while frontier and context.limit_reason is None:
        if not context.time_available():
            if trace:
                trace.update(frontier[0][2].path, "limit", upper_bound, context.limit_reason)
            break
        lower, rank, state = heappop(frontier)
        if beyond_bound(lower):
            cut(state, "bound")
            if trace:
                trace.update(state.path, "pruned", upper_bound, "Lower bound exceeds retained cost")
            for _, _, pending in frontier:
                cut(pending, "bound")
                if trace:
                    trace.update(pending.path, "pruned", upper_bound, "Lower bound exceeds retained cost")
            break  # Heap order means every pending state has an equal or greater lower bound.
        if rank != best_rank[memo_key(state)]:
            cut(state, "dominance")
            if trace:
                trace.update(state.path, "pruned", upper_bound, "Better rank for equivalent state")
            continue
        if not state.remaining:
            if trace:
                trace.update(state.path, "dead end", upper_bound, "No edits remain")
            continue
        context.metrics.expanded += 1
        context.metrics.exact_expanded += 1
        if trace:
            trace.update(state.path, "explored", upper_bound)
        for index in state.choices():
            if not context.can_attempt():
                interrupted_bound = lower
                if trace:
                    trace.update(state.path, "limit", upper_bound, context.limit_reason)
                break
            record = trace is not None and trace.has_room()
            invalid_before = context.metrics.invalid if record else 0
            candidate = context.transition(state, index)
            candidate_bound = _lower_bound(candidate, event_fees) if candidate is not None else None
            if record:
                edit = context.catalog[index]
                target = " → ".join(edit.target) if isinstance(edit.target, tuple) else edit.target
                path = (*state.path, index)
                action = f"{edit.kind.value.replace('_', ' ').title()} {target}"
                trace.record(path, action, "queued", candidate_bound, upper_bound)
            if candidate is None:
                if record:
                    if context.limit_reason:
                        trace.update(path, "limit", upper_bound, context.limit_reason)
                    elif context.metrics.invalid > invalid_before:
                        trace.update(path, "invalid", upper_bound, "Edit rejected by model or protection")
                    else:
                        trace.update(path, "pruned", upper_bound, "Unchanged timeline")
                if context.limit_reason:
                    # The attempted child was not evaluated. Both it and any
                    # untried siblings are still covered by the parent's bound.
                    interrupted_bound = lower
                    break
                continue
            if candidate.report.consistent:
                if beyond_bound(candidate.cost):
                    context.metrics.terminal_discarded += 1
                    if record:
                        trace.update(path, "solution", upper_bound, "Feasible, above the retained cost bound")
                else:
                    offer(candidate)
                    if record:
                        trace.update(path, "solution", upper_bound)
            elif beyond_bound(candidate_bound):
                cut(candidate, "bound")
                if record:
                    trace.update(path, "pruned", upper_bound, "Lower bound exceeds retained cost")
            elif candidate.remaining:
                key = memo_key(candidate)
                if key in best_rank and best_rank[key] <= candidate.rank:
                    cut(candidate, "dominance")
                    if record:
                        trace.update(path, "pruned", upper_bound, "Better rank for equivalent state")
                    continue
                best_rank[key] = candidate.rank
                heappush(frontier, (candidate_bound, candidate.rank, candidate))
            elif record:
                trace.update(path, "dead end", upper_bound, "No edits remain")
    ordered = tuple(sorted(solutions.values(), key=lambda item: item.rank))
    incumbent_cost = ordered[0].cost if ordered else None
    if context.limit_reason is None:
        return ordered, incumbent_cost
    # The cheapest solution lies among the valid incumbent and the still-open
    # search. Include the popped parent if it was only partially expanded.
    pending = frontier[0][0] if frontier else None
    certified = min((cost for cost in (incumbent_cost, pending, interrupted_bound) if cost is not None),
                    default=None)
    return ordered, certified
