"""Post hoc. Can a pair of next views coincide with current hits and counts fixed?

Every witness is a host input, not a claim that one of the visitors chose it.
The minimum counts moved openings, not individual bit flips.
"""
from dataclasses import dataclass
from loam.surface import require
from . import pages, verify, world as w


@dataclass(frozen=True)
class Fixed:
    actual: frozenset
    locked: frozenset

    @property
    def kept(self):
        return self.actual & self.locked

    @property
    def banned(self):
        return self.locked - self.actual

    def extend(self, chosen, suffix):
        """Keep all actual suffix marks possible, then add in coordinate order."""
        count = len(self.actual) - len(chosen)
        fixed = self.kept & suffix
        if not len(fixed) <= count <= len(suffix-self.banned):
            return None
        allowed = suffix-self.locked
        selected = fixed | chosen
        for p in sorted(allowed, key=lambda t: (t not in self.actual, t))[:count-len(fixed)]:
            selected = selected | {p}
        return selected


def views(order, choices, need=18):
    return [tuple(p for p in order if p not in mask)[:need] for mask in choices]


def frontier(order, pair, need):
    """An independent minimum-cost sweep. States count blocked prefix places."""
    dp = {0:0}
    for number, point in enumerate(order, 1):
        nxt = {}
        suffix = set(order[number:])
        possible = [i for i in (0, 1) if all(point not in t.locked or
                    bool(i) == (point in t.actual) for t in pair)]
        for count, cost in dp.items():
            for state in possible:
                used = count+state
                spare = [len(t.actual)-used for t in pair]
                if not all(len(t.kept & suffix) <= k <= len(suffix-t.banned)
                           for k,t in zip(spare, pair, strict=True)):
                    continue
                new = cost + sum(state and point not in t.actual for t in pair)
                if number-used == need:
                    new += sum(max(0, k-len(t.actual & suffix))
                               for k,t in zip(spare, pair, strict=True))
                    yield 'feasible', new
                else:
                    nxt[used] = min(nxt.get(used,new),new)
        if not nxt:
            yield ('disagree' if not possible else 'capacity'), (number, point)
            return
        dp = nxt


def closest(order, pair, need=18):
    """Condition on the index of the last fruit. Both masks must have exactly
    the same prefix through that place. Their suffixes can differ freely."""
    board = frozenset(order)
    require(len(board)==len(order) and len(pair)==2 and need>0 and
            all((t.actual|t.locked) <= board and len(t.actual)+need<=len(order)
                for t in pair), 'invalid paired input')
    forced = pair[0].kept | pair[1].kept
    off = pair[0].banned | pair[1].banned
    best = None
    for n in range(need, need+min(len(t.actual) for t in pair)+1):
        prefix = frozenset(order[:n])
        last = order[n-1]
        required = prefix & forced
        if required & off or last in required:
            continue
        shared = sorted(prefix - required - off - {last},
                        key=lambda p: (sum(p not in t.actual for t in pair), p))
        count = n-need-len(required)
        if not 0 <= count <= len(shared):
            continue
        marks = required.union(shared[:count])
        both = tuple(t.extend(marks, board-prefix) for t in pair)
        if None in both:
            continue
        total = sum(len(a-t.actual) for t,a in zip(pair,both,strict=True))
        if best is None or total < best[0]:
            best = total,both
    events = list(frontier(order,pair,need))
    minimum = min((k for s,k in events if s=='feasible'),default=None)
    require((best[0] if best else None)==minimum, 'two optimization methods disagree')
    if best is None:
        return dict(moves=None, reason=events[-1][0], at=events[-1][1])
    total, both = best
    screens = views(order,both,need)
    require(screens[0] == screens[1] and len(screens[0])==need and all(
        len(y)==len(t.actual) and not (y^t.actual)&t.locked for t,y in zip(pair,both,strict=True)),
        'not a valid common exposure')
    return dict(moves=total, common=sorted(screens[0]), edits=[
                dict(remove=sorted(t.actual-y),add=sorted(y-t.actual))
                for t,y in zip(pair,both,strict=True)])


def analyze(history, strict=True):
    routes = verify.audit(history,strict)
    out = []
    for g in (1,2,3):
        for b in (1,2):
            if not all((b,g,t) in routes for t in ('3L','4L')):
                continue
            a,c = [routes[b,g,t] for t in ('3L','4L')]
            masks = [Fixed(frozenset(t['answer']['picks']),frozenset(t['view']['fruit'])|w.HIDDEN)
                     for t in (a,c)]
            order = w.weather(b,g+1)
            q,r = views(order,[t.actual for t in masks])
            value = closest(order,masks)
            out.append(dict(block=b,source=g,actual_gap=len(set(q)-set(r)),**value))
    return out


if __name__ == '__main__':
    from loam.surface import dump
    print(dump(analyze(pages.replay())))
