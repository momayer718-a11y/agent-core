"""Find equally rewarding alternatives actually tried on the same visit."""
from dataclasses import dataclass
from loam.surface import require
from . import review as r


@dataclass(frozen=True)
class Twin:
    key: str
    trial: int
    earlier: int
    size: int
    score: int
    opened_only: tuple
    trial_only: tuple
    successors: tuple


def twin_actions(h):
    require(set(h) == set(r.book.CASES), 'incomplete observations')
    candidates = []
    for k, visit in sorted(h.items()):
        if visit['case']['gen'] == 4:
            continue
        final = visit['answer']
        f, y = r.fruits(visit), r.picks(visit)
        for j, t in enumerate(visit['tests'], 1):
            z = frozenset(t['picks'])
            if y == z or len(y) != len(z) or (y & f) != (z & f):
                continue
            require(0 < len(z) <= 50 and t['score'] == final['score']
                    and t['n'] == final['n'] == len(z & f), 'invalid equal harvest pair')
            prior = [i for i, item in enumerate(visit['tests'], 1)
                     if item['expr'] == visit['info']['end']]
            later = tuple(sorted(v for v, row in h.items() if row['case']['parent'] == k))
            require(len(later) == (1 if visit['case']['gen'] else 4), 'missing successor')
            candidates.append(Twin(k, j, min(prior, default=0), len(y), t['score'],
                                   tuple(sorted(y-z)), tuple(sorted(z-y)), later))
    return candidates


def effects(h, pair, name):
    """Hold the actual successor's mask fixed. This is NOT a second action."""
    require(name in pair.successors, 'wrong continuation')
    b, c = h[pair.key], h[name]
    a = h[name[:3]+'F0']
    f = r.fruits(c)
    z = b['tests'][pair.trial-1]['picks']
    require(r.crop(c, r.picks(b)) == f, 'original outcome differs')
    other = r.crop(c, z)
    return (tuple(sorted(f-other)), tuple(sorted(other-f)),
            len(f & r.picks(a)), len(other & r.picks(a)),
            len(f & r.picks(c)), len(other & r.picks(c)))


if __name__ == '__main__':
    h = r.book.replay()
    for pair in twin_actions(h):
        print(pair)
        for next_id in pair.successors:
            print(next_id, effects(h, pair, next_id))
