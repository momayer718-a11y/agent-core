"""Read only. Rebuild all outputs and audit by bit sets and direct replay."""
import json
import struct
from pathlib import Path
from functools import reduce
from operator import and_
from itertools import combinations
import study

if not __debug__:
    raise SystemExit('Assertions required')
root = Path(__file__).resolve().parent
U = range(1024)
bits = [1 << i for i in range(10)]
full = (1 << 1024)-1


def mask(indices):
    return sum(1 << y for y in indices)


def audit(r, blob):
    f = []
    for y in U:
        z = 0
        for i, (inputs, table) in enumerate(r['rules']):
            index = sum(2**j for j, k in enumerate(inputs) if y & bits[k])
            if table & (1 << index):
                z += bits[i]
        f.append(z)
    path = r['path']
    assert len(set(path[:-1])) == len(path)-1
    assert list(map(f.__getitem__, path[:-1])) == path[1:]
    x = path[-1]
    cycle = path[path.index(x):-1]
    assert len(cycle) == r['period']
    goal = cycle[12 % len(cycle)]
    assert r['target'] == goal
    raw = bytes.fromhex(blob)
    assert len(raw) == 22528
    success = []
    for j, bit in enumerate([0]+bits):
        ends = struct.unpack_from('<1024H', raw, 2048*j)
        for y in U:
            z = (y & bit) | (f[y] & ~bit)
            for _ in range(11):
                z = f[z]
            assert z == ends[y]
        success.append(mask(y for y in U if ends[y] == goal))
    if len(cycle) == 1:
        assert 'keys' not in r
        return
    active = sum(b for b in bits if len({z & b for z in cycle}) > 1)
    assert active == r['active']
    match = {b: mask(y for y in U if not (y ^ x) & b) for b in bits}
    sets = [reduce(and_, (match[b] for b in bits if s & b), full) for s in U]
    keys = []
    for s in U:
        if not sets[s] & ~success[0] and all(k & s != k for k in keys):
            keys.append(s)
    assert keys == r['keys']
    hard = [s for s in keys if all(not sets[s] & ~v for v in success[1:])]
    assert hard == r['hard']
    assert sum(v >> x & 1 for v in success[1:]) == r['x_hits']
    pairs = [(a, b) for a, b in combinations(keys, 2) if a & b == 0]
    qual = [(a, b) for a, b in pairs if a & active and b & active]
    assert len(pairs) == r['disjoint'] and len(qual) == r['qualified']
    assert sum((a | b | active) == active for a, b in qual) == r['moving']
    assert sum(a in hard and b in hard for a, b in qual) == r['robust']
    core = reduce(and_, keys)
    assert core == sum(b for b in bits if not success[0] >> (x ^ b) & 1)
    groups = [mask(y for y in U if (y ^ x).bit_count() == d) for d in range(11)]
    predictions = dict(any=reduce(int.__or__, map(sets.__getitem__, keys)),
                       shortest=sets[min(keys, key=int.bit_count)], active=sets[active],
                       distance=sum(g for g in groups if
                                    (g & success[0]).bit_count()*2 >= g.bit_count()),
                       yes=full, no=0, exact=success[0])
    for name, p in predictions.items():
        counts = [sum((a & v).bit_count() for v in outcomes)
                  for a in (p, full ^ p)
                  for outcomes in (success[1:], [full ^ s for s in success[1:]])]
        assert counts == r['cm'][name] and sum(counts[1:3]) == r['errors'][name]


lines = (root/'networks.jsonl').read_text().splitlines()
blobs = []
for i in range(4):
    batch = (root/f'ends{i}.txt').read_text().splitlines()
    assert len(batch) == 64
    blobs.extend(batch)
assert len(lines) == len(blobs) == 256
rows = []
for seed, (line, blob) in enumerate(zip(lines, blobs), 29001):
    r = json.loads(line)
    assert (r, blob) == study.run(seed)
    audit(r, blob)
    rows.append(r)
study.summary(rows)
osc = [r for r in rows if r['period'] > 1]
cores = [reduce(and_, r['keys']) for r in osc]
print('multi, keys, hard, x stable', sum(len(r['keys']) > 1 for r in osc),
      sum(len(r['keys']) for r in osc), sum(len(r['hard']) for r in osc),
      sum(r['x_hits'] == 10 for r in osc))
print('nonempty cores, with static bits, only static bits',
      sum(map(bool, cores)), sum(bool(c & ~r['active']) for c, r in zip(cores, osc)),
      [r['seed'] for c, r in zip(cores, osc) if c and not c & r['active']])
print('PASS 256 networks')
