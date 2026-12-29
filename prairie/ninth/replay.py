"""Follow the fault through the first dry interval and on to exact recurrence."""
from collections import Counter
from itertools import permutations
from source import circles
from world import advance, canonical, classify, hit, moves, table, walk

FIELDS = ('life ring seed target mode phase oldperiod prefix period dry rewet permanent firstnew '
          'same result repeat erased calendar permutations wetmutual strict')


def status(b, life, target, s, schedule=()):
    pre, cycle = walk(b, life, target, s, schedule=schedule)
    return classify(b, life, target, cycle)[0]


def faults(b, life, target, old):
    for i, s in enumerate(old):
        ns, laid, flipped = advance(b, life, s)
        assert ns == old[(i+1) % len(old)]
        if laid == target:
            yield 'paint', i
        if flipped and s[0] == target:
            yield 'push', i


def break_once(b, life, target, old, kind, i):
    pre = old[i]
    state, fresh, _ = advance(b, life, pre, permit=kind != 'push',
                              skip=target if kind == 'paint' else -1)
    eligible = [k for k in range(6) if k not in (target, fresh)]
    held = tuple(0 if k in eligible else v for k, v in enumerate(state[2]))
    erased = (*state[:2], held)
    clock = tuple(hit(j) for j in old[i+1:]+old[:i+1]) if fresh != target else ()
    return state, erased, clock, eligible


def observe(key, b, old, kind, i):
    life, _, seed, target = key
    state, erased, clock, eligible = break_once(b, life, target, old, kind, i)
    pre, cycle = walk(b, life, target, state)
    seq = pre+cycle+cycle[:1]
    result, repeat = classify(b, life, target, cycle)
    dry = next((t for t, s in enumerate(seq) if not s[2][target]), -1)
    rewet = next((t for t, s in enumerate(seq)
                  if dry >= 0 and t > dry and s[2][target]), -1)
    permanent = (1+max((t for t, s in enumerate(seq) if not s[2][target]), default=-1)
                 if result in ('W', 'D', 'R') else -1)
    same = int(canonical(cycle) == old) if cycle else -1
    novel = -1
    if rewet >= 0:
        used = set(moves(old+old[:1]))
        novel = next((t for t, pair in enumerate(moves([old[i]]+seq[:rewet+1]))
                      if pair not in used), -1)
    remove = status(b, life, target, erased)
    gate = status(b, life, target, state, clock)
    failed = {'W', 'N', 'I'}
    strict = int(result == 'R' and novel >= 0 and remove in failed and gate in failed)
    count, good = 0, 0
    if strict:
        for pattern in sorted(set(permutations(state[2][k] for k in eligible))):
            q = list(state[2])
            for k, value in zip(eligible, pattern):
                q[k] = value
            code = status(b, life, target, (*state[:2], tuple(q)))
            assert code != '?'
            count += 1
            good += int(code in ('R', 'D'))
    return (*key, kind, i, len(old), len(pre), len(cycle), dry, rewet, permanent,
            novel, same, result, repeat, remove, gate, count, good, strict)


def replay():
    for key, b, ring in circles():
        for kind, i in faults(b, key[0], key[-1], ring):
            yield observe(key, b, ring, kind, i)


def summarize(records):
    counts = {}
    for rec in records:
        r = dict(zip(FIELDS.split(), rec, strict=True))
        tag = r['life'], r['mode']
        c = counts.setdefault(tag, Counter())
        c['all'] += 1
        c['dry'] += r['dry'] >= 0
        c['rewet'] += r['rewet'] >= 0
        c['unknown'] += '?' in (r['result'], r['erased'], r['calendar'])
        c[r['result']] += 1
        if r['result'] == 'R' and r['dry'] >= 0:
            c['recovered'] += 1
            c['old'] += r['same']
            if r['firstnew'] >= 0:
                c['newstep'] += 1
                c['erase_fails'] += r['erased'] in 'WNI'
                c['gate_fails'] += r['calendar'] in 'WNI'
                c['strict'] += r['strict']
    for k, c in counts.items():
        print(k, dict(c), flush=True)


if __name__ == '__main__':
    rows = list(replay())
    table('events.csv', FIELDS, rows)
    summarize(rows)
