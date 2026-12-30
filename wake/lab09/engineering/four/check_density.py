"""Check schedule counts without the subset formula or the published onsets."""

from collections import Counter, defaultdict
from csv import DictReader
from functools import lru_cache
from itertools import product

FIELDS = "subsets clean dirty with_U no_pick_dirty hit zero lead twin_wrong".split()


def rows(name):
    with open(name+".csv", encoding="ascii", newline="") as f:
        return list(DictReader(f))


def pattern(stage, kind):
    worlds = rows(stage+"_"+kind+"_work")
    data = rows(stage+"_"+kind+"_marks")
    freq = Counter()
    for r in data:
        w = worlds[int(r["world"])]
        if w["gate"] not in ("A", "B"):
            continue
        true_bit = "1" if w["gate"] == "A" else "2"
        copy = data[int(r["slot"])+90]
        twin = worlds[int(copy["world"])]
        assert twin["gate"] == "twin"+w["gate"]
        assert twin["effectA"] == twin["effectB"] == "0"*24
        assert copy["local"] == r["local"] and twin["Y"] == w["Y"]
        y = w["Y"]
        errors = "".join("1" if y[i] != w["M"][i] else "0" for i in range(24))
        reports = r["local"]
        start = (reports+true_bit).index(true_bit)+1
        assert set(reports).intersection("12") <= {true_bit}
        assert all(d == true_bit for d in reports[start-1:])
        if start <= 24:
            assert "1" in errors[:start-1]
        freq[errors, start] += 1
    assert sum(freq.values()) == 2304
    return freq


def schedule_errors(errors):
    # DP state = number of queries and first erroneous query (0 if none).
    counts = Counter({(0, 0): 1})
    for t, e in enumerate(errors, 1):
        selected = Counter()
        for (k, first), n in counts.items():
            selected[k+1, first or (t if e == "1" else 0)] += n
        counts.update(selected)
    assert counts.total() == 2**len(errors)
    return counts


def direct(errors, start):
    mask = int(errors[:12][::-1], 2)
    raw = Counter()
    for calls in range(4096):
        flags = mask & calls
        first = (flags & -flags).bit_length()
        raw[calls.bit_count(), first] += 1
        # No correct pick may count if the earliest physical error was used.
        if mask and calls & (mask & -mask):
            assert first < start
    assert raw == schedule_errors(errors[:12])


def contribution(first, u, c, n):
    possible = first >= c
    assert not possible or u < c
    return Counter(subsets=n, clean=n*(not first), dirty=n*bool(first),
                   with_U=n*(first > 0 and first == u), no_pick_dirty=n*(first > 0 and c > 24),
                   hit=n*possible, zero=n*(first == c), lead=n*max(first-c, 0),
                   twin_wrong=n*possible)


@lru_cache(maxsize=None)
def exact(errors, start):
    direct(errors, start)
    u = errors.find("1")+1
    all_k = defaultdict(Counter)
    phase = defaultdict(Counter)
    for (k, first), n in schedule_errors(errors).items():
        all_k[k].update(contribution(first, u, start, n))
    for j in range(4):
        first = min((i for i, e in enumerate(errors, 1) if i % 4 == j and e == "1"),
                    default=0)
        phase[j] = contribution(first, u, start, 1)
    return all_k, phase


def run():
    if not __debug__:
        raise RuntimeError("enable assertions")
    expected = {"density": {}, "phases": {}}
    timeline = {}
    for stage, kind in product(("dev", "test"), ("queue", "cool")):
        for (errors, c), n in pattern(stage, kind).items():
            timeline[stage, kind, errors, c] = n
            for table, stats in zip(("density", "phases"), exact(errors, c), strict=True):
                for k, record in stats.items():
                    counts = expected[table].setdefault((stage, kind, k), Counter())
                    counts.update({key: n*val for key, val in record.items()})
        original = [r for r in rows(stage+"_scores") if r["machine"] == kind and
                    r["view"] == "sparse" and r["gate"] in ("A", "B") and r["method"] == "local"]
        for key in ("dirty", "hit", "lead", "zero", "clean"):
            reference = sum(int(r[key]) for r in original)
            assert reference == sum(expected["phases"][stage, kind, j][key] for j in range(4))
    for row in rows("timelines"):
        key = row["stage"], row["machine"], row["errors"], int(row["C"])
        assert int(row["copies"]) == timeline.pop(key)
    assert not timeline
    for table, field in (("density", "k"), ("phases", "residue")):
        for row in rows(table):
            key = row.pop("stage"), row.pop("machine"), int(row.pop(field))
            total = expected[table].pop(key)
            assert row == {k: str(total[k]) for k in FIELDS}, (table, key)
        assert not expected[table]
    size = exact.cache_info().currsize
    exact.cache_clear()
    return size


if __name__ == "__main__":
    print("patterns with all short schedules and full DP checked", run())
