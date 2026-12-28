"""Read-only verification. Negative controls operate on in-memory copies."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
from contrast import diagnostic
from freeze import freeze
from rig import HERE, TRAIN, TEST, OPS, ATOMS, WIRES, bits, training
from score import observe, score
from visits import replay


def check(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(x):
    return json.dumps(x, sort_keys=True, allow_nan=False)


def match(actual, expected, label):
    check(canonical(actual) == canonical(expected), label)


def load(name):
    return json.loads((HERE/name).read_text())


def reject(fn, reason):
    try:
        fn()
    except ValueError as e:
        check(str(e) == reason, 'unexpected reason: ' + str(e))
        return reason
    raise ValueError('accepted corrupt input: '+reason)


def independent(x, wire, op):
    # Alternate implementation. Unroll each tick with a truth table and two registers.
    ab = x[:2]
    history = []
    for tape in (x[2:4], x[4:6], x[6:]):
        r = ''.join(ab[int(port)] for port in wire)
        r = ''.join('0' if 'S'+str(i) in op else ch for i, ch in enumerate(r))
        m = ''.join('0' if 'M'+str(i) in op else ch for i, ch in enumerate(tape))
        out = ''.join('0110'[int(a+b, 2)] for a, b in zip(r, m))
        nxt = ''.join(ab[i] if 'F'+str(i) in op else out[i] for i in (0, 1))
        history.append([ab, r, m, out, nxt])
        ab = nxt
    return [[''.join(t[3][i] for t in history) for i in (0, 1)], history]


def audit(rows, lock, scores):
    # Derive main counts again without score.groups or the selected membership lists.
    counts = Counter()
    n = 0
    deck = list(range(256))
    random.Random(909).shuffle(deck)
    check(len(set(TRAIN) & set(TEST)) == 0 and len(set(bits(i) for i in (*TRAIN,*TEST))) == 80,
          'input overlap')
    check(len(rows) == 192 and len({(r['seed'], r['wire']) for r in rows}) == 192, 'coverage')
    check(len(ATOMS) == 8 and len(set(OPS)) == 16 and WIRES == ('01','11','00'), 'design')
    for r in rows:
        s, w, x = r['seed'], r['wire'], r['x']
        check(s in TEST and x == format(deck[s-1], '08b') and w in WIRES, 'input')
        runs = r['runs']
        for op in ('', *OPS):
            check(runs[op] == independent(x, w, op), 'trace')
        for side in '01':
            check(runs['X'+side] == runs[''], 'replacement')
            check(runs['X'+side+'+M'+str(1-int(side))] == runs['M'+str(1-int(side))],
                  'replacement in pair')
        if w == '01':
            continue
        for a in ATOMS:
            k, side = a
            for i in (0, 1):
                n += 1
                y = runs[a][0][i] != runs[''][0][i]
                name = k != 'X' and side == str(i)
                local = (k in 'SM' and side == str(i)) or (k == 'F' and side == w[i])
                edge = local or (k in 'SM' and side == w[i])
                pred = lock['lanes'][str(i)]['wires'][w]['predictions'][a]
                for label, z in [('name',name),('atoms',name),('local',local),('edge',edge),('union',edge)]:
                    check(pred[label] == z, 'frozen membership')
                    counts[label] += int(y != z)
    check(n == scores['groups']['main']['n'] == 2048, 'main denominator')
    for k, v in counts.items():
        check(v == scores['groups']['main'][k]['errors'], 'main errors')
    return dict(counts)


def verify():
    csv = (HERE/'visits.csv').read_text()
    visit = replay(csv)
    match(visit, load('visits.json'), 'visits')
    lock = load('lock.json')
    match(lock, freeze(training()), 'lock')
    for name, digest in (
        ('lock.json','654b1fd3978bdf51e68161167c612e4317dd86b3400aea3e9a6399c18ee6d294'),
        ('visits.csv','1796746b64917507b0789b85168e89b0aa49e46e65f62314cdd83498fa055fea')):
        check(hashlib.sha256((HERE/name).read_text().encode()).hexdigest() == digest, name)
    rows = [json.loads(s) for s in (HERE/'traces.jsonl').read_text().splitlines()]
    match(rows, observe(), 'recorder')
    scores = score(rows, lock)
    match(scores, load('scores.json'), 'scores')
    contrast = diagnostic(rows, scores)
    match(contrast, load('contrast.json'), 'contrast')
    counts = audit(rows, lock, scores)
    check(scores['groups']['all']['n'] == 6144, 'total denominator')
    check(scores['groups']['main']['edge']['errors'] == contrast['main']['wire_floor'], 'floor')
    bad = load('lock.json')
    bad['lanes']['0']['wires']['11']['predictions']['S1']['edge'] ^= 1
    damaged = json.loads(json.dumps(rows))
    damaged[0]['runs']['S0'][1][0][4] = 'xx'
    rejected = [
        reject(lambda: replay(csv.rsplit('\n', 2)[0]), 'visit schema or count'),
        reject(lambda: replay(csv.replace('1010,1110,2,1010', '1010,1010,2,1010')), 'slot, condition or read'),
        reject(lambda: replay(csv.replace('1100,0,1100', '1100,0,1111')), 'invalid seal'),
        reject(lambda: match(bad, lock, 'lock'), 'lock'),
        reject(lambda: audit(damaged, lock, scores), 'trace')]
    print('visits', visit['rows'], visit['totals'])
    print('main 2048', counts, 'all 6144', scores['groups']['all']['edge'])
    print('trace runs', len(rows)*17, 'disagreements', contrast['main']['conflicts'])
    print('rejected', rejected)
    return visit, scores, contrast, rejected


if __name__ == '__main__':
    verify()
    print('PASS')
