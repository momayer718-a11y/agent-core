"""All half-wet layouts and both last strokes. Contact graphs are sufficient."""
from collections import Counter
from functools import lru_cache
from itertools import combinations, product
from film import circuit, history, reach, erode, potentials, write


def layouts(w, word):
    n = 4*w
    graphs = Counter()
    sample = {}
    for ids in combinations(range(n), n//2):
        g = tuple(v for v in ids if v+w in ids)
        graphs[g] += 1
        sample.setdefault(g, ids)

    @lru_cache(None)
    def status(s, g):
        net = circuit(set(s), w, g)
        seen = reach(net)
        if -2 not in seen:
            return False, (), ()
        val = potentials(net, seen)
        flowing = tuple(v for v in g if v in seen and v+w in seen and val[v] != val[v+w])
        needed = tuple(v for v in flowing if -2 not in reach(net, (v, v+w)))
        return True, flowing, needed

    def check(s, g):
        return status(s, tuple(v for v in g if v in s and v+w in s))

    @lru_cache(None)
    def stroke(s, i):
        a = set(s)
        erode(a, w, 4, (True, i//2, i%2))
        return frozenset(a)

    rain = [(False, int(k)//2, int(k)%2) for k in word]
    prefix = []
    for first in [(True, 0, 0), None]:
        sites = set(range(n))
        states = []
        for e in [first] + rain:
            if e:
                erode(sites, w, 4, e)
            states.append(frozenset(sites))
        prefix.append(states)
    a, b = (p[-1] for p in prefix)
    counts, pairs, firsts = Counter(), Counter(), {}
    for g, weight in graphs.items():
        counts['born'] += 64*weight*len(g)
        pairs['total'] += 64*weight
        pairs['born'] += 64*weight*bool(g)
        pairs['multiple'] += 64*weight*(len(g) > 1)
        counts['multiple'] += 64*weight*len(g)*(len(g) > 1)
        flowed = [set().union(*(check(s, g)[1] for s in p)) for p in prefix]
        candidates = [v for v in g if v in a and v+w in a and (v not in b or v+w not in b)]
        if not candidates:
            continue
        for i, j in product(range(8), repeat=2):
            seen = set()
            mid = stroke(a, i)
            end = stroke(mid, j)
            ctrl = stroke(stroke(b, i), j)
            for v in candidates:
                def tag(name):
                    counts[name] += weight
                    seen.add(name)
                    firsts.setdefault(name, [sample[g], v, i, j])
                tag('longer_at_five')
                if v in flowed[0]:
                    continue
                tag('idle_through_five')
                if v not in flowed[1]:
                    tag('both_idle')
                if v not in check(mid, g)[1]:
                    continue
                tag('flow_six')
                if v in check(mid, g)[2] or v not in check(end, g)[2]:
                    continue
                tag('needed_seven')
                if v in flowed[1]:
                    continue
                tag('both_then_needed')
                if len(g)>1:
                    tag('several_then_needed')
                if check(ctrl, g)[0]:
                    continue
                tag('out')
                # Reinstate only the missing beads, their horizontal bonds and v.
                restored = ctrl | {v, v+w}
                surviving = tuple(u for u in g if u == v or (u in ctrl and u+w in ctrl))
                if v in check(restored, surviving)[2]:
                    tag('repair')
                    if len(g)>1:
                        tag('several_repair')
            for name in seen:
                pairs[name] += weight
    return [w, word, len(graphs), [n-len(a), n-len(b)], dict(sorted(pairs.items())),
            dict(sorted(counts.items())), dict(sorted(firsts.items()))]


def all_layouts():
    for w, word in [(3, '1534'), (4, '1364')]:
        yield layouts(w, word)


if __name__ == '__main__':
    write(all_layouts())
