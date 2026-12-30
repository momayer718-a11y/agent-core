"""Decisions on immutable prefixes of one stream. No simulator state."""

def immediate(arrivals, returns, actions):
    return 0


def fixed(arrivals, returns, actions):
    return int(len(arrivals) > 1)


def estimate(arrivals, returns, actions, index):
    """Look up a gap. The initial item has its own key, zero."""
    gaps = (0,) + tuple(y - x for x, y in zip(arrivals, arrivals[1:]))
    cost, count = [0, 0], [0, 0]
    for j, finish in enumerate(returns):
        if gaps[j] == gaps[index]:
            move = actions[j]
            cost[move] += finish - arrivals[j]
            count[move] += 1
    return tuple((cost[m], count[m]) if count[m] else (m + 1, 1) for m in (0, 1))


def prefer_wait(costs):
    (a, n), (b, m) = costs
    return int(b * n < a * m)


def learn(arrivals, returns, actions):
    return prefer_wait(estimate(arrivals, returns, actions, -1))


def mismatch(arrivals, returns, actions):
    if not actions:
        return 0
    return prefer_wait(estimate(arrivals, returns, actions, -2))


def erase(arrivals, returns, actions):
    return learn(arrivals[-1:], (), ())
