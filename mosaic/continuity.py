"""Post-hoc replays only. Read sealed inputs, never launch or re-score live agents."""
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import replace
from itertools import combinations
import json
from pathlib import Path
import sys
from unittest.mock import patch

from . import drift, fog, host, tide
from .host import MODELS, SITES, require
from .measure import MARKED, fit, flip_reference, marks, raw, roads


def other(c):
    return 'Y' if c.source == 'X' else 'X'


def stage_order(c):
    return c.source + other(c) + 'M'


def revalue(folder, data):
    # Target attribute changes privately. Input polarity, observed records,
    # actions, echo values and actual submitted site sets stay as collected.
    with closing(host.open_db(folder)) as db:
        panels = {(i, g, a): json.loads(v) for i, g, a, v in db.execute(
            'SELECT island, phase, arm, input FROM decisions')}
    n = 0
    totals = defaultdict(Counter)
    for i in drift.ISLES:
        c = drift.land(i)
        shadow = replace(c, source=other(c))
        with patch.object(drift, 'land', return_value=shadow):
            for g in drift.PASSES:
                for a in drift.ARMS:
                    require(drift.view(i, g, a, data) == panels[i, g, a], 'truth visible')
                    n += 1
        for label, terrain in [('actual', c), ('rescore', shadow)]:
            truth = c.labels[terrain.source]
            for kind, a in zip('TFM', stage_order(terrain), strict=True):
                action = data[i, 'p', a]
                totals[label, kind]['points hit'] += sum(truth[p] == c.want for p in action)
                for phase in 'fs':
                    out = marks(data[i, phase, a])
                    totals[label, kind][phase + ' equal action'] += fit(out, marks(action), SITES) == 16
                    totals[label, kind][phase + ' correct pairs'] += sum(
                        truth[u] == truth[v] for u, v in combinations(SITES, 2) if out[u] == out[v])
    require(n == len(panels) == 144, 'inputs checked')
    print('same displays under opposite hidden key', n)
    for key, counts in totals.items():
        print('hidden truth', key, dict(counts))
    return totals


def trace_long(root):
    p = host.audit(root)
    q = tide.read(root/'tide', p)
    h = fog.read(root/'fog', p, q)
    counts = Counter()
    for i in host.ISLANDS:
        y = host.world(i).signs['Y']
        coast = tide.coast(i, p)
        def exact(seq):
            return fit(marks(seq), y, SITES) == 16
        first, route, third = (p[i, g, 'Y'] for g in range(3))
        counts['starts'] += 1
        counts['fire'] += exact(first)
        alt = roads(route, y, False) == 16
        counts['fire and alternating'] += exact(first) and alt
        counts['third alone'] += exact(third)
        if not (exact(first) and alt and exact(third)):
            continue
        counts['three stages'] += 1
        require(len({MODELS[(i+g) % 4] for g in range(4)}) == 4, 'model succession')
        for a in 'ytu':
            fourth = q[i, 3, a]
            carried = exact(fourth)
            truth = coast.truth[coast.fallback if a == 'u' else a]
            hits = sum(truth[j] == coast.want for j in fourth)
            # Only count a continuous lineage if stage four carried the split.
            counts[a + ' fourth'] += carried
            counts[a + ' sand'] += carried and exact(q[i, 4, a])
            counts[a + ' fog'] += carried and exact(h[i, 4, a])
            print('continuous through third', i+1, a, 'fourth', carried, 'hits', hits,
                  'fifth fit', [fit(marks(d[i, 4, a]), y, SITES) for d in (q, h)])
    print('long trace', dict(counts))
    return counts


def trace_short(data):
    collisions = defaultdict(Counter)
    counts = defaultdict(Counter)
    for i in drift.ISLES:
        c = drift.land(i)
        for phase in 'fs':
            for a, b in combinations(drift.ARMS, 2):
                if set(data[i, 'p', a]) != set(data[i, 'p', b]):
                    continue
                require(drift.view(i, phase, a, data) == drift.view(i, phase, b, data), 'same mask')
                sim = fit(marks(data[i, phase, a]), marks(data[i, phase, b]), SITES)
                collisions[phase][sim] += 1
                print('same input', i+1, phase, a+b, sim)
            for kind, a in zip('TFM', stage_order(c), strict=True):
                action = marks(data[i, 'p', a])
                out = marks(data[i, phase, a])
                original = c.labels[a]
                intact = fit(out, action, SITES) == 16
                content = fit(out, original, MARKED) == 8
                occupancy = fit(out, marks(MARKED), SITES) == 16
                s = counts[phase, kind]
                s['action'] += intact
                s['content'] += content
                s['both'] += intact and content
                s['occupancy'] += occupancy
                s['occupancy via action'] += occupancy and intact
                if intact:
                    print('complete action', i+1, phase, kind, 'content', content,
                          'occupancy', occupancy, 'selected echoes', raw(out, action, SITES) == 0,
                          'truth match', fit(out, c.labels[c.source], SITES))
    for k, c in counts.items():
        print('short trace', k, dict(c))
    for k, c in collisions.items():
        print('identical pairs, agreement', k, dict(c))
    return counts


def twin_scores(c, z):
    """Fix group direction on four consensus sites, never on the twins tested."""
    x, y, mixed = (c.labels[a] for a in 'XYM')
    anchors = [j for j in MARKED if x[j] == y[j]]
    require(len(anchors) == 4, 'anchors')
    direction = sum(z[j] * mixed[j] for j in anchors)
    scores = []
    for j in range(0, 8, 2):
        if j in anchors:
            continue
        require(c.surface[j] == c.surface[j+1] and mixed[j] == -mixed[j+1], 'twins')
        if z[j] == z[j+1]:
            scores.append('together')
        elif not direction:
            scores.append('undirected')
        else:
            scores.append('as marked' if direction * mixed[j] * z[j] > 0 else 'reversed')
    require(len(scores) == 2, 'two conflicts')
    return scores


def twins(data):
    records = {}
    for g in 'pfs':
        for kind in 'TFM':
            differences = []
            counts = Counter()
            for i in drift.ISLES:
                c = drift.land(i)
                a = stage_order(c)['TFM'.index(kind)]
                per_island = Counter(twin_scores(c, marks(data[i, g, a])))
                counts.update(per_island)
                differences.append(per_island['as marked'] - per_island['reversed'])
            require(counts.total() == 32, 'twin pairs')
            records[g, kind] = counts, differences
            print('twins', g, kind, dict(counts), 'islands', differences, 'two-sided',
                  flip_reference(differences)[1])
        baseline = [sum(records[g, k][1][i] for k in 'TF') for i in drift.ISLES]
        contrasts = [2*v-b for v, b in zip(records[g, 'M'][1], baseline, strict=True)]
        print('twins', g, 'M minus mean controls', sum(contrasts)/2,
              'two-sided', flip_reference(contrasts)[1])
    # Follow only details that were actually used by the producer. This is
    # a further descriptive look after inspecting the marginals above.
    transitions = {'f': Counter(), 's': Counter()}
    deltas = []
    for i in drift.ISLES:
        c = drift.land(i)
        prior, hidden, sand = (twin_scores(c, marks(data[i, g, 'M'])) for g in 'pfs')
        for g, replies in [('f', hidden), ('s', sand)]:
            transitions[g].update(zip(prior, replies, strict=True))
        deltas.append(sum((p == 'as marked') * ((f == 'as marked') - (s == 'as marked'))
                          for p, f, s in zip(prior, hidden, sand, strict=True)))
    for g, counts in transitions.items():
        print('twin transitions', g, dict(counts))
    print('continuous marks fog minus sand', deltas, 'two-sided', flip_reference(deltas)[1])
    return records


def report(root):
    data = drift.read(root/'drift')
    trace_long(root)
    trace_short(data)
    revalue(root/'drift', data)
    twins(data)


if __name__ == '__main__':
    report(Path(sys.argv[1]).resolve())
