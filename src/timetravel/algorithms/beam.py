"""Bounded-width heuristic search over single-use edits."""

from ..repair import SearchContext, SearchState


def beam_search(context: SearchContext, original: SearchState, width: int) -> tuple[SearchState, ...]:
    """Retain the lowest violation counts at each depth, then prefer lower cost."""
    frontier = [original]
    solutions = {}
    while frontier and context.limit_reason is None:
        next_level = {}
        for state in frontier:
            if context.limit_reason is not None:
                break
            context.metrics.expanded += 1
            for index in state.choices():
                if not context.can_attempt():
                    break
                candidate = context.transition(state, index)
                if candidate is None:
                    continue
                if candidate.report.consistent:
                    previous = solutions.get(candidate.key)
                    if previous is None or candidate.rank < previous.rank:
                        solutions[candidate.key] = candidate
                    if len(solutions) > context.limits.max_alternatives:
                        del solutions[max(solutions, key=lambda key: solutions[key].rank)]
                elif candidate.remaining:
                    identity = (candidate.key, candidate.remaining) if context.state_only else candidate.path
                    rank = (len(candidate.report.violations), candidate.rank)
                    previous = next_level.get(identity)
                    if previous is not None and previous[0] <= rank:
                        context.metrics.pruned += 1
                        continue
                    if previous is not None:
                        context.metrics.pruned += 1
                    next_level[identity] = rank, candidate
                    if len(next_level) > width:
                        del next_level[max(next_level, key=lambda key: next_level[key][0])]
                        context.metrics.beam_width_pruned += 1
                        context.metrics.pruned += 1
        frontier = [state for _, state in sorted(next_level.values(), key=lambda entry: entry[0])]
    return tuple(sorted(solutions.values(), key=lambda state: state.rank))
