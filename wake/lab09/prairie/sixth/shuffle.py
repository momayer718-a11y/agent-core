"""Remove the alignment of the repair graph with the ring."""
from collections import Counter, defaultdict
from math import factorial
from time import process_time
import json
from circle import classes, perm, rings, length, probes, measures, diff, value
from order import schedules, play, top
from splice import matchings, switches

N = 12


def run():
    boards = list(matchings(range(N)))
    ix, blocks = classes(boards, N)
    good = [s for s in schedules() if s['category']==0]
    image, out, old = top(boards, ix, blocks, good)
    # Conjugating one fixed schedule by all permutations. In the coordinates
    # of the schedule every input is uniform. On return, conditional on a
    # cycle type all targets of that type have equal weight.
    base = perm(boards[0])
    ps = [perm(b) for b in boards]
    volume = Counter(rings(base, p) for p in ps)
    types = [Counter(rings(p, perm(image[b][i])) for b, p in zip(boards, ps))
             for i in range(4)]
    assert types[1:] == types[:-1]
    denom = factorial(N)
    mult = {k: v*(denom//len(boards))//volume[k] for k, v in types[0].items()}
    assert sum(mult[k]*volume[k] for k in mult) == denom
    masks = defaultdict(list)
    for idx, p in enumerate(boards):
        masks[ix[p]].append(idx)
    rows = []
    for i in range(len(blocks)):
        ref = ps[masks[i][0]]
        row = [sum(mult.get(rings(ref, ps[j]), 0) for j in ids) for ids in masks.values()]
        assert sum(row)==denom
        rows.append(row)
    data = measures(rows, [probes(blocks, N, k) for k in (1, 2)])
    freq, examples = Counter(), {}
    hit = [0]*4
    for m in boards:
        for p in switches(m):
            a, b = ix[m], ix[p]
            key = min(a, b), max(a, b)
            freq[key] += 1
            examples.setdefault(key, (m, p) if a<=b else (p, m))
            for i in range(4):
                hit[i] += image[m][i]!=image[p][i]
    assert hit[:3]==hit[1:] and sum(freq.values())==155925
    lines, cases, counts = [], {}, defaultdict(Counter)
    for key, w in sorted(freq.items()):
        a, b = key
        kind = 'same' if a==b else 'hidden' if length(blocks[a][0])==length(blocks[b][0]) else 'plain'
        d, x, y = (diff(r, s) for r, s in zip(data[a], data[b]))
        tv = sum(z for z in d if z>0)
        tr = sum((int(u>v)-int(u<v))*d[i] for i, u, v in zip(out, old[a], old[b]))
        lines.append([a, b, w, kind, tv, value(x), value(y), tr])
        c = counts[kind]
        c['pairs'] += w
        for tag, val in [('V', tv), ('B1', value(x)), ('B2', value(y))]:
            if val:
                c[tag] += w
            assert 0 <= val <= (tv*24)
        c['negative' if tr<0 else 'positive' if tr>0 else 'neutral'] += w
        assert tv*155925 <= hit[0]*denom
        for tag, score in [(kind, tv), ('reverse', -tr)]:
            if score > cases.get(tag, {}).get('score', 0):
                cases[tag] = dict(score=score, index=key, boards=examples[key], V=tv, transfer=tr,
                                  old_diff=diff(old[a], old[b]), new_on_old=[d[i] for i in out])
    return dict(denominator=denom, volume=volume, kernel=mult, mass_by_type=types[0],
                survivors=hit, counts=counts, examples=cases, records=lines)


if __name__ == '__main__':
    start = process_time()
    print(json.dumps(run(), separators=(',', ':')))
    print('CPU', process_time()-start, file=__import__('sys').stderr)
