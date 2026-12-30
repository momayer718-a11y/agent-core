"""One participant. Only its own old arrival/return pairs and new arrivals enter."""

from collections import defaultdict


def cue(previous, current):
    if len(previous) < 2:
        return None
    return previous[-1]-previous[-2], current-previous[-1]


def fit(history):
    observations = defaultdict(set)
    times = []
    returns = set()
    for arrival, done in history:
        if done <= arrival or (times and times[-1] >= arrival):
            raise ValueError("invalid local example")
        returns.add(done-arrival)
        key = cue(times, arrival)
        if key is not None:
            observations[key].add(done-arrival)
        times.append(arrival)
    return returns, dict(observations)


def choose(table, key):
    durations, by_cue = table
    if not durations:
        return 0, "empty"
    if key not in by_cue:
        return 0, "unseen"
    if len(durations) == 1:
        return 0, "flat"
    if len(by_cue[key]) > 1:
        return 0, "mixed"
    if max(durations) not in by_cue[key]:
        return 0, "lower"
    return 1, "yield"


class Local:
    def __init__(self, history):
        self.table = fit(history)
        self.arrivals = [a for a, _ in history]
        self.last_return = max((d for _, d in history), default=-1)
        self.notes = []

    def act(self, now):
        if self.last_return >= now:
            raise ValueError("history is not in the past")
        key = cue(self.arrivals, now)
        delay, reason = choose(self.table, key)
        self.notes.append((now, key, delay, reason))
        self.arrivals.append(now)
        return delay


class Script:
    """A control only. Its actions are set before the target round opens."""

    def __init__(self, choices, reason):
        self.choices = iter(choices)
        self.reason = reason
        self.notes = []

    def act(self, now):
        delay = next(self.choices)
        self.notes.append((now, None, delay, self.reason))
        return delay


def replay_schedule(history, length):
    # This control knows how many old arrivals belong to the last cycle.
    table = fit(history)
    slots = [a for a, _ in history]
    return tuple(choose(table, cue(slots[:i], slots[i]))[0]
                 for i in range(len(slots)-length, len(slots)))
