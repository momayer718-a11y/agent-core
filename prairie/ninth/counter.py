"""Two independently omitted deposits, starting from the undisturbed old cycle."""
from collections import Counter
from world import advance, canonical, classify, hit, moves, table, walk
from source import circles
from replay import break_once, faults, status

FIELDS = ('life ring seed target phase age edge cut single prior joint dry wet new same '
          'prior_dry firstdiff skipped_hit')


def describe(b, life, target, old, i, start):
    pre, cycle = walk(b, life, target, start)
    code = classify(b, life, target, cycle)[0]
    seq = pre+cycle+cycle[:1]
    dry = next((t for t, s in enumerate(seq) if not s[2][target]), -1)
    wet = next((t for t, s in enumerate(seq)
                if dry >= 0 and t > dry and s[2][target]), -1)
    novel = -1
    if wet >= 0:
        used = set(moves(old+old[:1]))
        novel = next((t for t, pair in enumerate(moves([old[i]]+seq[:wet+1]))
                      if pair not in used), -1)
    return code, dry, wet, novel, int(canonical(cycle) == old) if cycle else -1


def prior_fault(b, life, target, old, i, age, edge, cut):
    """Either lose a single earlier deposit or shorten only that deposit by one tick."""
    j = i-age
    state, _, _ = advance(b, life, old[j % len(old)], skip=edge)
    if cut == 'short':
        q = list(state[-1])
        q[edge] = max(q[edge], life-1)
        state = (*state[:2], tuple(q))
    for t in range(j+1, i+1):
        assert state[:2] == old[t%len(old)][:2]
        regular, _, _ = advance(b, life, state)
        if regular[:2] != old[(t+1)%len(old)][:2]:
            return None, None, t-i
        if t == i:
            broken, _, _ = advance(b, life, state, skip=target)
            return regular, broken, 0
        state = regular
    raise RuntimeError('missing historical event')


def pairs():
    for key, b, old in circles():
        life, _, seed, target = key
        for kind, i in faults(b, life, target, old):
            if kind != 'paint':
                continue
            one = break_once(b, life, target, old, kind, i)[0]
            single = status(b, life, target, one)
            for age in range(1, life):
                start = old[(i-age) % len(old)]
                _, edge, _ = advance(b, life, start)
                if edge in (-1, target):
                    continue
                for cut in ('omit', 'short'):
                    base = *key, i, age, edge, cut, single
                    regular, joint, early = prior_fault(b, life, target, old, i, age, edge, cut)
                    if regular is None:
                        yield (*base, '-', '-', -1, -1, -1, -1, -1, early, -1)
                        continue
                    prior, pdry, *_ = describe(b, life, target, old, i, regular)
                    outcome = describe(b, life, target, old, i, joint)
                    # Synchronize both faults until the first change in motion.
                    first, skipped = -1, -1
                    s, d = one, joint
                    for t in range(1, life+1):
                        if s == d:
                            break
                        assert s[:2] == d[:2]
                        if hit(s) != hit(d):
                            first, skipped = t, s[0]
                            assert hit(s) and s[0] == edge
                            break
                        s, d = advance(b, life, s)[0], advance(b, life, d)[0]
                    if first < 0:
                        assert s == d and outcome[0] == single
                    yield (*base, prior, *outcome, pdry, first, skipped)


def report(records):
    for cut in ('omit', 'short'):
        local = [dict(zip(FIELDS.split(), r, strict=True)) for r in records if r[7] == cut]
        counts = Counter((r['life'], r['joint'] == '-', r['single'], r['joint']) for r in local)
        interesting = [r for r in local if r['single'] == 'N' and r['joint'] == 'R'
                       and r['dry'] >= 0 and r['new'] >= 0]
        print(cut, len(local), counts)
        print('rescues', len(interesting), 'events', len({(r['life'], r['ring'], r['phase'])
              for r in interesting}), 'prior', Counter(r['prior'] for r in interesting))


if __name__ == '__main__':
    records = list(pairs())
    table('counter.csv', FIELDS, records)
    report(records)
