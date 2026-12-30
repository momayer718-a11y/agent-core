"""Recheck alignment without using derived metrics or the stored deletion lists."""

from collections import Counter

import audit
from field_audit import other


def check(data, result):
    rows, usage = [], []
    total = Counter({k: 0 for k in
                     "count added cancelled added_known kept lost gained connected worse_a".split()})
    for i, item in enumerate(data):
        arms = item["arms"]
        kept = arms["keep"][0]
        choices, isolated, labels = [], [], []
        for name in ("exact", "neutral"):
            work = arms[name][0]
            acts = [r[1] for r in work]
            choices.append(acts)
            singles = [k for k in range(4, 15) if acts[k-1:k+2] == [1, 0, 1]]
            isolated.append(singles)
            first = Counter(work[k][0] for k in singles)
            repeat = any(n >= 2 for n in first.values())
            good = (sum(r[4] for r in work) < sum(v[4] for v in kept)
                    and all(x[j] <= y[j] for x, y in zip(work, kept) for j in range(4, 7)))
            sensitive = False
            history = [r[:4] for r in work]
            fn = audit.known if name == "exact" else other
            for k in range(4, 16):
                local = history[:k]
                target = history[k][0]
                short, long = [], []
                for j in range(1, k):
                    reduced = list(local)
                    removed = reduced.pop(j)
                    if audit.pick(reduced, target, fn) != acts[k]:
                        sensitive = True
                        (long if removed[2] > removed[1] else short).append(j)
                if name == "neutral" and not acts[k] and target not in {r[0] for r in local}:
                    usage.append([i, k, short, long])
            labels.append([int(repeat), int(repeat and good and sensitive)])
        added, cancelled, lost, gained, adjacent = [], [], [], [], []
        a, b = choices
        for k in range(4, 16):
            if a[k] > b[k]:
                added.append(k)
                signal = kept[k][0]
                total["added_known"] += int(any(v[0] == signal for v in kept[:k]))
            if a[k] < b[k]:
                cancelled.append(k)
            if k in isolated[0] and k not in isolated[1]:
                lost.append(k)
                if not b[k] and b[k-1]+b[k+1] < 2:
                    adjacent.append(k)
            elif k in isolated[1] and k not in isolated[0]:
                gained.append(k)
            elif k in isolated[1]:
                total["kept"] += 1
        rows.append([added, cancelled, lost, gained, adjacent, *labels])
        total["count"] += 1
        total["worse_a"] += int(any(new[4] > old[4] for new, old in
                                    zip(arms["neutral"][0], arms["exact"][0])))
        for key, segment in zip(["added", "cancelled", "lost", "gained", "connected"], rows[-1][:5]):
            total[key] += len(segment)
        for col, name in enumerate(("repeat", "criterion")):
            total["%s_%d%d" % (name, labels[0][col], labels[1][col])] += 1
    summary = dict(count=len(usage), short=sum(1 for _, _, s, _ in usage if s),
                   long=sum(1 for _, _, _, t in usage if t),
                   both=sum(1 for _, _, s, t in usage if s and t),
                   neither=sum(1 for _, _, s, t in usage if not s and not t),
                   short_rows=sum(len(x[2]) for x in usage), long_rows=sum(len(x[3]) for x in usage))
    audit.same(result, dict(positions=rows, borrowed=usage, probes=summary, changes=total))
