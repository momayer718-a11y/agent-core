"""A one-slot roller. Physical events are advanced in ticks, independent of scores."""

from collections import namedtuple

Job = namedtuple("Job", "at submit start done")
WINDOW = 12


def serve(words, reset, phase, first, count, actors=None):
    result = ([], [])
    for i in range(first, first+count):
        begin = WINDOW*i
        arrivals = tuple(begin+w[i % len(w)] for w in words)
        submissions = [None, None]
        queue = []
        active = None
        ready = begin
        completed = 0
        for now in range(begin, begin+WINDOW):
            if active is not None:
                who, start = active
                if now != start+1:
                    raise AssertionError("non-unit work")
                result[who].append(Job(arrivals[who], submissions[who], start, now))
                active = None
                completed += 1
                if completed == 2:
                    break
            entrants = []
            for who in (0, 1):
                if arrivals[who] == now:
                    delay = actors[who].act(now) if actors is not None else 0
                    if type(delay) is not int or delay not in (0, 1):
                        raise ValueError("choice outside admissible wait")
                    submissions[who] = now+delay
                if submissions[who] == now:
                    entrants.append(who)
            if len(entrants) == 2:
                ready = now+reset
                if (i+phase) % 2:
                    entrants.reverse()
            queue.extend(entrants)
            if queue and now >= ready:
                active = queue.pop(0), now
        if completed != 2 or queue or active is not None:
            raise AssertionError("unfinished or repeated job")
    return tuple(map(tuple, result))


def visible(jobs):
    return tuple((j.at, j.done) for j in jobs)


def lessons(words, reset, phase):
    """Target prefix, genuine other-machine prefix and two mismatched donors."""
    n = len(words[0])
    first = serve(words, reset, phase, 0, 2*n)
    foreign = serve(words, 3-reset, phase, 0, 2*n)
    a, b = words
    wrong_left = serve((a, tuple(1-x for x in b)), reset, phase, 0, 2*n)
    wrong_right = serve((tuple(1-x for x in a), b), reset, phase, 0, 2*n)
    sources = {"home": tuple(map(visible, first)), "away": tuple(map(visible, foreign)),
               "wrong": (visible(wrong_left[0]), visible(wrong_right[1]))}
    for pair in sources.values():
        for side in (0, 1):
            if tuple(a for a, _ in pair[side]) != tuple(j.at for j in first[side]):
                raise AssertionError("changed local arrival history")
    return first, sources, (foreign, wrong_left, wrong_right)
