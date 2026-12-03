"""Best-first branch and bound over the finite repair catalog."""

from heapq import heappop, heappush

from ..repair import SearchContext, SearchState
from .greedy import greedy


def branch_and_bound(context: SearchContext, original: SearchState, use_greedy_bound: bool) -> tuple[SearchState, ...]:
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

    def beyond_bound(state: SearchState) -> bool:
        # Nonnegative edit fees make the cumulative cost a lower bound.
        return upper_bound is not None and state.cost > upper_bound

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

    frontier = [(original.rank, original)]
    best_rank = {memo_key(original): original.rank}
    if trace:
        trace.record((), "Original timeline", "queued", original.cost, upper_bound)
        if context.limit_reason:
            trace.update((), "limit", upper_bound, context.limit_reason)
    while frontier and context.limit_reason is None:
        if not context.time_available():
            if trace:
                trace.update(frontier[0][1].path, "limit", upper_bound, context.limit_reason)
            break
        rank, state = heappop(frontier)
        if beyond_bound(state):
            cut(state, "bound")
            if trace:
                trace.update(state.path, "pruned", upper_bound, "Cost exceeds upper bound")
            for _, pending in frontier:
                cut(pending, "bound")
                if trace:
                    trace.update(pending.path, "pruned", upper_bound, "Cost exceeds upper bound")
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
                if trace:
                    trace.update(state.path, "limit", upper_bound, context.limit_reason)
                break
            record = trace is not None and trace.has_room()
            invalid_before = context.metrics.invalid if record else 0
            candidate = context.transition(state, index)
            if record:
                edit = context.catalog[index]
                target = " → ".join(edit.target) if isinstance(edit.target, tuple) else edit.target
                path = (*state.path, index)
                action = f"{edit.kind.value.replace('_', ' ').title()} {target}"
                trace.record(path, action, "queued", candidate.cost if candidate else None, upper_bound)
            if candidate is None:
                if record:
                    if context.limit_reason:
                        trace.update(path, "limit", upper_bound, context.limit_reason)
                    elif context.metrics.invalid > invalid_before:
                        trace.update(path, "invalid", upper_bound, "Edit rejected by model or protection")
                    else:
                        trace.update(path, "pruned", upper_bound, "Unchanged timeline")
                continue
            if candidate.report.consistent:
                if beyond_bound(candidate):
                    context.metrics.terminal_discarded += 1
                    if record:
                        trace.update(path, "solution", upper_bound, "Feasible, above the retained cost bound")
                else:
                    offer(candidate)
                    if record:
                        trace.update(path, "solution", upper_bound)
            elif beyond_bound(candidate):
                cut(candidate, "bound")
                if record:
                    trace.update(path, "pruned", upper_bound, "Cost exceeds upper bound")
            elif candidate.remaining:
                key = memo_key(candidate)
                if key in best_rank and best_rank[key] <= candidate.rank:
                    cut(candidate, "dominance")
                    if record:
                        trace.update(path, "pruned", upper_bound, "Better rank for equivalent state")
                    continue
                best_rank[key] = candidate.rank
                heappush(frontier, (candidate.rank, candidate))
            elif record:
                trace.update(path, "dead end", upper_bound, "No edits remain")
    context.time_available()
    return tuple(sorted(solutions.values(), key=lambda item: item.rank))
