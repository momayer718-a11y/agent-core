"""Integer service durations. A snapshot is taken just before new starts."""
from collections import Counter
from functools import lru_cache
from itertools import product
import json
from timing import pull


def rotate_min(x):
    return min(x[i:]+x[:i] for i in range(len(x)))


def budget(w, s):
    k = min(s.count('0'), s.count('1'))
    B = max(a+b for a, b in zip(w, w[1:]+w[:1]))
    b = w[0]+max(w[1], w[-1])
    return k, B, b, sum(w)-k*B


def ready(x):
    s, rest = x
    return tuple(i for i, a in enumerate(s) if not rest[i] and s[i-1]+a == '10')


@lru_cache(maxsize=65536)
def tick(w, x, hold):
    s, rest = x
    hit = tuple(i for i in ready(x) if not (hold and i == 0))
    left = list(rest)
    for i in hit:
        left[i] = w[i]
    out = list(s)
    for i, t in enumerate(left):
        if t == 1:
            out[i-1], out[i] = '0', '1'
        if t:
            left[i] -= 1
    return (''.join(out), tuple(left)), hit


def orbit(w, start, program=()):
    # program lists start ordinals where station 0 is ready but must wait.
    seen = {}
    states = []
    actions = []
    pending = iter(program)
    due = next(pending, None)
    count = 0
    x = start
    while len(states) < 2_000_000:
        if due is None:
            if x in seen:
                return states, actions, seen[x]
            seen[x] = len(states)
        states.append(x)
        h = due == count and 0 in ready(x)
        if h:
            due = next(pending, None)
        x, hit = tick(w, x, h)
        count += 0 in hit
        actions.append(hit)
    raise RuntimeError('unresolved')


def evaluate(actions, transient, k, B, W, n):
    cycle = actions[transient:]
    period = len(cycle)
    traces = []
    fails = Counter()
    for i in range(n):
        t = [j for j, a in enumerate(cycle) if i in a]
        if not t:
            raise RuntimeError('stalled')
        g = tuple(v-u-B for u, v in zip([t[-1]-period]+t[:-1], t))
        if period*k != max(k*B, W)*len(t):
            fails['rate'] += 1
        if period*k != W*len(t):
            fails['scaled'] += 1
        if any(a < 0 for a in g) or any(a != g[(j+k) % len(g)] for j, a in enumerate(g)):
            fails['shape'] += 1
        if W <= k*B and any(g):
            fails['lock'] += 1
        offset = sum(i in a for a in actions[:transient])
        traces.append(tuple(g[(j-offset) % len(g)] for j in range(k)))
    if len({rotate_min(t) for t in traces}) != 1:
        fails['disagree'] += 1
    return [transient, period, traces[0], dict(fails)]


def survey(w):
    n = len(w)
    ports, starts = set(), []
    for bits in product('01', repeat=n):
        if '0' not in bits or '1' not in bits:
            continue
        s = ''.join(bits)
        k, B, b, m = budget(w, s)
        states, acts, lag = orbit(w, (s, (0,)*n))
        starts.append(evaluate(acts, lag, k, B, sum(w), n))
        ports.update(x for x in states[lag:] if 0 in ready(x))
    tested = []
    for x in sorted(ports):
        k, B, b, m = budget(w, x[0])
        _, acts, lag = orbit(w, x)
        source = evaluate(acts, lag, k, B, sum(w), n)[2]
        trials, counts = [], Counter()
        once = pull(source, 0)
        for q in range(2*k+1):
            instr = (0, q) if q else (0,)
            _, acts, lag = orbit(w, x, instr)
            row = evaluate(acts, lag, k, B, sum(w), n)
            trials.append(row)
            y = row[2]
            change = rotate_min(y) != rotate_min(source)
            if not q:
                counts['one_miss'] += once != y
                counts['one_new'] += change
                continue
            both = pull(once, q)
            lost = m > 0 and b < B and q < k and not any(source[1:q+1])
            counts['predicted_loss'] += lost
            counts['two_new'] += change
            for name, p in [('repeat', both), ('single', once), ('rule', once if lost else both)]:
                counts[name+'_miss'] += p != y
                counts[name+'_rhythm'] += rotate_min(p) != rotate_min(y)
        tested.append([x[0], ''.join(map(str, x[1])), source, trials, dict(counts)])
    return dict(w=w, starts=starts, ports=tested)


if __name__ == '__main__':
    for n in range(3, 8):
        for w in product((1, 2), repeat=n):
            print(json.dumps(survey(w), separators=(',', ':')))
