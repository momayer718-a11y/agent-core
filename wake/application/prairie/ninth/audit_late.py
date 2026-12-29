"""Independent checks for the two scan and questioning protocols."""
from collections import Counter, defaultdict
from itertools import product, combinations
from audit import demand, data, compare, grid


def spans(x):
    closed = [j+1 for j, bit in enumerate(x) if bit == '0']
    return (closed[0], closed[-1]) if closed else (0, 0)


def annotated(n):
    return [tuple(x)+spans(x) for x in grid(n)]


def chosen(n, mode):
    if mode == 'full':
        return list(range(1 << n))
    return [i for i, x in enumerate(grid(n)) if x.count('0') <= (2 if mode == 'P' else 1)
            or (mode != 'P' and sum(u != v for u, v in zip(x, x[1:])) <= 1)]

def templates(n):
    # A value of one column predicts a response. List all functions of
    # each single column, including constants, without using the formula.
    rows = annotated(n)
    result = set()
    for values in zip(*rows):
        order = list(dict.fromkeys(values))
        sites = [order.index(x) for x in values]
        for labels in product('01', repeat=len(order)):
            result.add(''.join(labels[i] for i in sites))
    return sorted(result)


def projections(rows, idx, link):
    # For a test case enumerate all pairs of possible stops. A surviving
    # input coordinate must support both. The only possibilities here are
    # the real pair, or none if their mutual contact was never formed.
    n = len(rows[0])-2
    obs = [rows[i] for i in idx]
    values = [set(col) for col in zip(*obs)]
    pairs = {(a, b): {(r[a], r[b]) for r in obs}
             for b in range(1, n+2) for a in range(b)}
    if not link:
        del pairs[n, n+1]
    viable = []
    for r in rows:
        possible = set()
        for p, q in product(values[n], values[n+1]):
            w = r[:n]+(p, q)
            if all((w[a], w[b]) in allowed for (a, b), allowed in pairs.items()):
                possible.add(w)
        demand(possible <= {r}, (r, possible))
        viable.append(bool(possible))
    return viable


def check_sweep(source, n, valid):
    xs = grid(n)
    rows = annotated(n)
    for mode in ('full', 'P', 'S', 'cut'):
        selection = chosen(n, mode)
        allowed = projections(rows, selection, mode != 'cut')
        profiles = [[tuple(i for i in selection if rows[i][k] == x)
                     for k, x in enumerate(r)] for r in rows]
        r = dict(n=n, mode=mode, trained=len(selection), tables=0, passed=0, lost_rows=0,
                 undecided_rows=0, empty_rows=0, wrong_only=0, relative_loss=0,
                 relative_gain=0, first_loss=None, first_gain=None,
                 form_errors=0, first_form=None)
        for t in grid(len(xs)):
            r['tables'] += 1
            initial_error = None
            for i, support in enumerate(profiles):
                choices = set('01') if allowed[i] else set()
                for neighbours in support:
                    choices.intersection_update(t[k] for k in neighbours)
                    if not choices:
                        break
                r['lost_rows'] += t[i] not in choices
                r['undecided_rows'] += len(choices) == 2
                r['empty_rows'] += not choices
                r['wrong_only'] += (len(choices) == 1 and t[i] not in choices)
                if choices != {t[i]} and initial_error is None:
                    initial_error = xs[i]
            ok = initial_error is None
            r['passed'] += ok
            if mode == 'full':
                demand(ok == (t in valid), ('single-column criterion', t))
            if ok != (t in valid):
                r['form_errors'] += 1
                r['first_form'] = r['first_form'] or t
                if ok:
                    r['relative_gain'] += 1
                    r['first_gain'] = r['first_gain'] or t
                else:
                    r['relative_loss'] += 1
                    r['first_loss'] = r['first_loss'] or [t, initial_error]
        compare(source, r)


def large(source):
    # With S the missing pairs are exactly those with both stops internal
    # and distinct. Count these from the inside length, not by enumeration.
    for n in range(2, 21):
        p = 1+n*(n+1)//2
        s = 3*n-2
        for mode in ('P', 'S', 'cut'):
            bad = 2**(n-2) - (n-1) if mode == 'S' else 0
            compare(source, dict(n=n, mode=mode, trained=p if mode == 'P' else s,
                                 groups=p, total=1 << n, passed=(1 << n)-bad,
                                 lost=bad, first_loss=[2, 3] if bad else None))
    demand(next(source, None) is None, 'extra sweep records')


def exact_games(source, n, valid):
    xs = grid(n)
    # Use subsets of hypotheses directly, generate reachable families
    # breadth first and solve in increasing order of family size.
    initial = frozenset(valid)
    stack = [initial]
    branches = {}
    while stack:
        family = stack.pop()
        if family in branches:
            continue
        splits = []
        for i in range(len(xs)):
            left = frozenset(t for t in family if t[i] == '0')
            if left and left != family:
                right = family-left
                splits.append((left, right))
                stack.extend([left, right])
        branches[family] = splits
    best, worst = {}, {}
    for family in sorted(branches, key=len):
        ways = branches[family]
        best[family] = min((1+max(best[u], best[v]) for u, v in ways), default=0)
        worst[family] = max((1+max(worst[u], worst[v]) for u, v in ways), default=0)
    # A fixed set must hit every disagreement set. Remove supersets.
    differences = {int(u, 2) ^ int(v, 2) for u, v in combinations(valid, 2)}
    minimal = [d for d in differences if not any(e != d and e & d == e for e in differences)]
    keep = lambda subset: all(d & subset for d in minimal)
    winning = [s for s in range(1 << len(xs)) if keep(s)]
    size = min(s.bit_count() for s in winning)
    first = max(s for s in winning if s.bit_count() == size)
    sets = [x for i, x in enumerate(xs) if first >> (len(xs)-1-i) & 1]
    near = sum(1 << (len(xs)-1-i) for i, x in enumerate(xs)
               if x.count('0') <= 1 or (x.count('0') == 2 and '00' in x))
    row = dict(n=n, mode='games', hypotheses=len(valid), subsets=1 << len(xs),
               separating=len(winning), fixed=size, first=sets, adjacent=keep(near),
               optimal=best[initial], adversarial=worst[initial], states=len(branches))
    compare(source, row)
    print('small games', n, size, best[initial], worst[initial], flush=True)


def oracle(source, n, valid, labels, kind):
    # Retain all complete responses consistent with the heard answers.
    # This is for validation only; the running device uses local sheets.
    xs = grid(n)
    base = [i for i in reversed(range(len(xs))) if xs[i].count('0') < 2]
    base = [len(xs)-1]+sorted(base[1:])
    pairs = [i for i, x in enumerate(xs) if x.count('0') == 2]
    by_trace = defaultdict(list)
    for t in valid:
        by_trace[''.join(t[i] for i in base)].append(t)
    h = Counter()
    outcome = Counter()
    first = {}
    for t in labels:
        choices = by_trace[''.join(t[i] for i in base)]
        asked = base.copy()
        for i in pairs:
            if len(choices) <= 1:
                break
            if len({u[i] for u in choices}) > 1:
                asked.append(i)
                choices = [u for u in choices if u[i] == t[i]]
        demand(len(choices) == 1, (n, t, choices))
        h[str(len(asked))] += 1
        if choices[0] != t:
            outcome['wrong'] += 1
            if not first:
                j = next(j for j, bit in enumerate(t) if bit != choices[0][j])
                first['wrong'] = [t, [xs[i] for i in asked], xs[j]]
        else:
            outcome['exact'] += 1
    compare(source, dict(n=n, mode=kind, tables=len(labels), histogram=h,
                         outcome=outcome, first=first))


def late():
    sweep = data('sweep')
    ask = data('ask')
    for n in range(2, 10):
        valid = templates(n)
        demand(len(valid) == 2**(n+2)+2*n-8, ('size', n))
        if n <= 4:
            check_sweep(sweep, n, set(valid))
            exact_games(ask, n, valid)
            other = sorted(set(grid(1 << n))-set(valid))
            oracle(ask, n, valid, other, 'outside')
        oracle(ask, n, valid, valid, 'promised')
    large(sweep)
    for n in range(2, 21):
        compare(ask, dict(n=n, mode='arrival', requests=3*n-2, asked=3*n-4,
                          trace='Q'*(n-1)+'0'+'Q'*(2*n-4)+'0Q'))
    demand(next(ask, None) is None, 'extra inquiry records')
    print('scans and responses verified')


if __name__ == '__main__':
    late()
