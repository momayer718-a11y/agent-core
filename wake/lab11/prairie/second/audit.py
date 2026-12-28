"""Check recorded scores independently and count paired outcomes."""
from collections import Counter
from itertools import permutations
from pathlib import Path
import json


def links(s):
    assert sorted(s) == list('1234567')
    return set(zip('0'+s, s+'0'))


def audit():
    rows = Path(__file__).with_name('data.jsonl').read_text().splitlines()
    assert len(rows) == 256
    counts = {k: Counter() for k in ('normal', 'closed', 'fixed', 'copy')}
    examples = {}
    pair = Counter()
    for seed, row in enumerate(rows, 22000):
        d = json.loads(row)
        assert seed == d['seed']
        def value(s, island=1):
            return sum(d['maps'][island][int(a)*8+int(b)] for a, b in links(s))
        for i, pop in enumerate((d['source'], d['local'])):
            scores = [value(s, i) for s in pop]
            assert len(scores) == 24 and scores == sorted(scores, reverse=True)
        assert d['cap'] == max(value(''.join(p)) for p in permutations('1234567'))
        assert max(map(value, d['source']+d['local'])) <= d['history'] <= d['cap']
        guests, hosts = d['source'][:4], d['local'][:20]
        g, h = [set.union(*map(links, pop)) for pop in (guests, hosts)]
        base = value(hosts[0])
        arms = d['arms']
        normal = arms['normal']
        for mode, c in counts.items():
            arm = arms[mode]
            s, t = arm['route'], arm['trace']
            assert len(t) == 25 and sorted(t) == t and t[-1] == value(s)
            assert t[0] == (base if mode == 'closed' else max(map(value, guests+hosts)))
            assert arm['event'] == (t[-1] > d['history'])
            c.update(event=int(arm['event']), top=int(t[-1] == d['cap']),
                     guest=int(s in guests), below=int(t[-1] < base),
                     tie=int(t[-1] == base), only=int(arm['event'] and not normal['event']),
                     normal_only=int(normal['event'] and not arm['event']))
        delta = normal['trace'][-1]-arms['closed']['trace'][-1]
        pair['win' if delta > 0 else 'loss' if delta < 0 else 'draw'] += 1
        e = links(normal['route'])
        mixed = bool(e & (g-h) and e & (h-g))
        fresh = bool(e-(g|h))
        if normal['event']:
            pair[mixed, fresh] += 1
        for key, hit in dict(mix=normal['event'] and mixed and fresh and
                             not any(arms[k]['event'] for k in ('closed','fixed','copy')),
                             loss=arms['closed']['event'] and not normal['event'],
                             copy=arms['copy']['event'] and not normal['event']).items():
            if hit and key not in examples:
                examples[key] = seed
    print(counts, pair, examples, sep='\n')


if __name__ == '__main__':
    audit()
