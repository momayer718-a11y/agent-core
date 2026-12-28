"""Find a minimum worst-case adaptive price-checking policy."""

from collections import defaultdict


def design(items, offers, plan):
    """Call the deterministic planner once per distinct, complete price vector."""
    rows = tuple(dict.fromkeys(offers))
    outcomes = []
    for row in rows:
        prices = dict(zip(items, row, strict=True))
        outcomes.append(tuple(sorted(plan(prices)["steps"][0]["cancel"])))

    def split(state, column):
        groups = defaultdict(list)
        for i in state:
            groups[rows[i][column]].append(i)
        return {value: tuple(group) for value, group in groups.items()}

    def resolved(state):
        first = outcomes[state[0]]
        return all(outcomes[i] == first for i in state)

    def optimize(state):
        """Yield unsolved smaller states. Return (optimal depth, first query)."""
        if resolved(state):
            return 0, None

        # Check every possible one-step solution before exploring any deep tree.
        candidates = []
        for col in range(len(items)):
            groups = split(state, col)
            if len(groups) < 2:
                continue  # Includes every question already asked on this path.
            if all(resolved(group) for group in groups.values()):
                for child in groups.values():
                    memo[child] = (0, None)
                return 1, col
            candidates.append((max(map(len, groups.values())), col))

        # All remaining solutions cost at least two. Try balanced splits first.
        best = len(state)
        for _, col in sorted(candidates):
            worst = 0
            for child in sorted(split(state, col).values(), key=len, reverse=True):
                if child not in memo:
                    yield child
                worst = max(worst, 1 + memo[child][0])
                if worst >= best:
                    break
            else:
                best, choice = worst, col
                if best == 2:
                    break
        # A nonconstant state has a distinguishing column. Each useful query
        # eliminates at least one row, so the first candidate beats len(state).
        return best, choice

    # Keep the search stack explicit; tree depth is independent of Python's
    # recursion limit. Different question orders can reach the very same state.
    root = tuple(range(len(rows)))
    memo = {}
    stack = [(root, optimize(root))]
    while stack:
        state, search = stack[-1]
        try:
            child = next(search)
        except StopIteration as done:
            memo[state] = done.value
            stack.pop()
        else:
            stack.append((child, optimize(child)))

    tree = {}
    pending = [(root, tree)]
    while pending:
        state, node = pending.pop()
        _, col = memo[state]
        if col is None:
            node["cancel"] = list(outcomes[state[0]])
            continue
        node["ask"] = items[col]
        branches = node["branches"] = {}
        for value, group in sorted(split(state, col).items()):
            child_node = branches[str(value)] = {}
            pending.append((group, child_node))
    return {"worst": memo[root][0], "tree": tree}
