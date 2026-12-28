"""Read-only replay and independent arithmetic-progression check."""
from collections import Counter, defaultdict
from itertools import combinations, permutations
from pathlib import Path
from echoes import records, encode


def check(ok, context):
    if not ok:
        raise ValueError(context)


def oracle(hits, end):
    events = defaultdict(list)
    for a, b, c in combinations(hits, 3):
        d = c-b
        if b-a == d and 3 <= d <= 16 and 1 <= c+d <= end:
            events[c+d].append(d)
    return dict(hits=hits, end=end,
                lit=[[t, sorted(events[t])] for t in sorted(events)])


def score(trace, period, totals, old=None):
    end = trace['end']
    goal = {end-period, end}
    lights = {t: ds for t, ds in trace['lit'] if t > end-2*period}
    extra = lights.keys() - goal
    missing = goal - lights.keys()
    stale = {t for t in range(end-2*period+1, end+1)
             if old and t % old == 0} - goal
    totals.update(rows=1, exact=int(not extra and not missing),
                  false=len(extra), missed=len(missing),
                  multi_false=sum(len(lights[t]) > 1 for t in extra),
                  stale_slots=len(stale), stale_hits=len(stale & extra),
                  eligible=int(bool(stale)), first=int(end-period in lights),
                  second=int(end in lights))
    return not extra and not missing, bool(stale)


def main():
    raw = Path(__file__).with_name('traces.jsonl').read_bytes().splitlines(True)
    quiet, change, surprise = Counter(), Counter(), Counter()
    passes = []
    for pair, row, line in zip(permutations(range(3, 17), 2), records(), raw, strict=True):
        p, q = pair
        check(pair == (row['p'], row['q']) and line == encode(row).encode(), pair)
        base = [-i*p for i in reversed(range(6))]
        after = base + [q, 2*q, 3*q, 4*q]
        for name, hits, end in [('quiet', base, 2*p), ('change', after, 6*q),
                                ('surprise', after+[5*q+1], 6*q)]:
            check(row[name] == oracle(hits, end), (pair, name))
        a, b, c = (row[k] for k in ('quiet', 'change', 'surprise'))
        check([v for v in b['lit'] if v[0] <= 5*q] ==
              [v for v in c['lit'] if v[0] <= 5*q], pair)
        ok, _ = score(a, p, quiet if q == (4 if p == 3 else 3) else Counter())
        exact, eligible = score(b, q, change, p)
        # Surprise is a real hit, not a third scored omission.
        surprise['announced'] += 5*q+1 in dict(c['lit'])
        surprise['changed_tail'] += b['lit'] != c['lit']
        if ok and exact and eligible:
            passes.append(pair)
    check((quiet['rows'], quiet['exact'], quiet['missed'], quiet['false']) ==
          (14, 6, 8, 0), quiet)
    check(tuple(change[k] for k in ('rows', 'exact', 'eligible', 'first', 'second',
          'false', 'missed', 'stale_slots', 'stale_hits', 'multi_false')) ==
          (182, 72, 156, 182, 78, 6, 104, 392, 6, 0), change)
    check(len(passes) == 23 and surprise == dict(announced=2, changed_tail=0), surprise)
    print('quiet', quiet, 'change', change, 'surprise', surprise)
    print('passes', len(passes), passes)


if __name__ == '__main__':
    main()
