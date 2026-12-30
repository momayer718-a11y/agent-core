"""Restoring absent records. Exhaustive batches and two separate single edits."""
from collections import Counter

from supply import ALL, LOTS, NAMES, offers, records, text_rows, triggered

WORLD = range(512)
BATCH = ("all", "present", "pivotal", "dual", "best_three")
TWO = ("renew", "on_flip", "pivotal_hit", "pivotal_always")


def policies():
    priority = sorted(WORLD, key=lambda w: (w.bit_count(), records(w)))
    actual = [bool(offers(m)) for m in WORLD]
    # One bit per possible later set, for an exact optimization over
    # all size-capped observers fixed BEFORE the actual change is known.
    later = (1 << 512)-1
    positive = sum(1 << m for m in WORLD if actual[m])
    columns = {bit: sum(1 << m for m in WORLD if m & bit) for bit in LOTS}

    def error(old, w):
        apart = later ^ positive if actual[old] else positive
        for b in LOTS:
            if b & w:
                apart &= columns[b] if b & old else later ^ columns[b]
        return apart.bit_count()

    watches = []
    info = []
    for m in WORLD:
        critical = sum(b for b in LOTS if actual[m ^ b] != actual[m])
        if actual[m]:
            present = dual = offers(m)[0]
        else:
            present = m
            dual = next(w for w in priority if not m & w and not actual[ALL ^ w])
        loss, best = min(((error(m, w), w) for w in priority if w.bit_count() <= 3),
                         key=lambda pair: pair[0])
        watches.append(dict(zip(BATCH, (ALL, present, critical, dual, best))))
        info.append((m, int(actual[m]), present, critical, dual, best, loss))
    return actual, watches, info


def batches(actual, watches):
    total = Counter()
    examined = Counter()
    wrong = Counter()
    example = {}
    for m in WORLD:
        for n in WORLD:
            changes = m ^ n
            size = changes.bit_count()
            total[size] += 1
            for tag, watch in watches[m].items():
                fire = triggered(watch, changes)
                if fire:
                    examined[tag, size] += 1
                elif actual[m] != actual[n]:
                    old = int(actual[m])
                    wrong[tag, size, old] += 1
                    key = tag, old
                    candidate = (size, m, n, watch)
                    if key not in example or candidate < example[key]:
                        example[key] = candidate
    totals = [(tag, k, total[k], examined[tag, k], wrong[tag, k, 1], wrong[tag, k, 0])
              for tag in BATCH for k in range(10)]
    sample = [(*key, *value) for key, value in sorted(example.items())]
    return totals, sample


def successive(actual, watches):
    counts = []
    sample = {}
    for tag in TWO:
        basis = "dual" if tag in ("renew", "on_flip") else "pivotal"
        pairs = first_bad = first_hits = next_hits = refreshes = 0
        errors = [0, 0]
        for m in WORLD:
            base = watches[m][basis]
            for a in LOTS:
                mid = m ^ a
                first = triggered(base, a)
                shown = actual[mid] if first else actual[m]
                refresh = (tag == "pivotal_always" or
                           first and (tag != "on_flip" or shown != actual[m]))
                watch = watches[mid][basis] if refresh else base
                for b in LOTS:
                    pairs += 1
                    first_bad += shown != actual[mid]
                    first_hits += first
                    refreshes += refresh
                    end = mid ^ b
                    second = triggered(watch, b)
                    next_hits += second
                    result = actual[end] if second else shown
                    if result != actual[end]:
                        value = int(result)
                        errors[value] += 1
                        key = tag, value
                        if key not in sample:
                            sample[key] = (m, NAMES[a], NAMES[b], base, int(first),
                                           int(refresh), mid, watch, int(second), end)
        counts.append((tag, pairs, first_bad, first_hits, refreshes, next_hits,
                       errors[1], errors[0]))
    return counts, [(*k, *v) for k, v in sorted(sample.items())]


def run():
    actual, watches, supports = policies()
    totals, examples = batches(actual, watches)
    counts, sequences = successive(actual, watches)
    return {
        "supports.csv": text_rows("start,truth,present,pivotal,dual,best_three,best_losses", supports),
        "batches.csv": text_rows("policy,edits,pairs,rechecks,false_yes,false_no", totals),
        "batches_examples.csv": text_rows("policy,wrong_answer,edits,start,end,watch", examples),
        "twice.csv": text_rows("policy,pairs,first_errors,first_hits,watch_refreshes,second_hits,"
                              "false_yes,false_no", counts),
        "twice_examples.csv": text_rows("policy,wrong_answer,start,a,b,watch,hit_a,renewed,"
                                       "middle,watch_after,hit_b,end", sequences),
    }


if __name__ == "__main__":
    print(run()["twice.csv"], end="")
