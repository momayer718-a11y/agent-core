"""Recover the most persistent motion for every condition using projected events."""
from collections import Counter, defaultdict
from audit_delay import trial
from audit_motion import cams, read, same, check


def assess(x, history, d, k):
    results = defaultdict(list)
    reference = []
    max_pair = max_independent = max_shared = 0
    for i in range(1 << k):
        pattern = format(i, '0%db' % k) if k else ''
        for lag in range(len(history)+1):
            motion, end = trial(x, history, (d, lag), bits=pattern)
            max_pair = max(max_pair, end)
            results[motion].append((i, lag))
            if lag == d:
                reference.append(motion)
    distribution = Counter()
    for motion, entries in results.items():
        private = {tag for tag, slot in entries}
        shifts = sorted(slot for tag, slot in entries)
        check(len(private) == len(entries), entries)
        check(all(b-a >= len(x) for a, b in zip(shifts, shifts[1:])), entries)
        distribution[len(entries)] += 1
    worst = max(distribution)
    winning = min((len(h), len(c), h, c) for (h, c), group in results.items()
                  if len(group) == worst)[2:]
    matches = []
    for i, replay in enumerate(reference):
        pattern = format(i, '0%db' % k) if k else ''
        slots, end = trial(x, history, (d,), bits=pattern, record=winning)
        max_independent = max(max_independent, end)
        for slot in slots:
            matches.append((i, slot))
        other, end = trial(x, history, (d,), bits=pattern, record=replay)
        max_shared = max(max_shared, end)
        check(other == (d,), (other, d))
    check(matches == results[winning], (matches, results[winning]))
    encoded = ' '.join(f'{i}/{slot}' for i, slot in matches)
    return (x, history, d, k, 1 << k, len(results),
            len(results)-distribution[1], worst, distribution[worst],
            *winning, encoded, len(reference), max_pair, max_independent, max_shared)


def replay_audit(verbose=False):
    saved = read('replays')
    observations = pairs = replacements = collisions = 0
    for n in range(2, 6):
        for x in cams(n, n):
            for depth in range(1, 4):
                for value in range(1 << depth):
                    before = format(value, '0%db' % depth)
                    for d in range(depth+1):
                        for k in range(8):
                            row = assess(x, before, d, k)
                            same(next(saved), row)
                            observations += 1
                            pairs += (depth+1) << k
                            replacements += 1 << k
                            collisions += row[6]
        if verbose:
            print('Projected through', n, 'teeth', observations, flush=True)
    check(next(saved, None) is None, 'extra row')
    counts = observations, pairs, replacements, collisions
    check(counts == (19200, 2193000, 612000, 1004), counts)
    return counts


if __name__ == '__main__':
    print(replay_audit(True))
