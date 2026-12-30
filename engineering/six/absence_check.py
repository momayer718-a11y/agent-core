"""Check every calendar with a tick server, running state and a combinatorial ambiguity count."""

import json
import sys
from collections import Counter
from hashlib import sha256
from math import comb
from pathlib import Path


def queue(a, b, w):
    submitted = [a + w, b]
    free = 0
    finished = [None, None]
    for tick in range(min(submitted), max(submitted) + 7):
        if submitted == [tick, tick]:
            free = tick + 2
        if tick < free:
            continue
        ready = [q for q in (1, 0) if submitted[q] <= tick and finished[q] is None]
        if ready:
            q = min(ready, key=submitted.__getitem__)
            finished[q] = free = tick + 2
        if all(finished):
            break
    return [
        [a, w, a + w, finished[0] - 2, finished[0]],
        [b, 0, b, finished[1] - 2, finished[1]],
    ]


def replay(when, which):
    hits = plan = 0
    pace = best = 1 << 60
    origin = last = None
    for j, (a, b) in enumerate(when):
        if not j:
            origin = a
        if j == 1:
            pace = a - last
        row = queue(a, b, plan)
        yield row
        last = a
        delay = row[0][-1] - a - plan
        best = min(best, delay)
        if which == "now":
            continue
        if delay > best + best:
            plan = best
            hits = 0
        elif which != "keep" and plan and a < origin + pace * j:
            hits = 0 if delay > best else hits + 1
            if hits == int(which):
                plan = 0


def check(path):
    report = json.loads(Path(path).read_bytes())
    n = report["n"]
    assert n in (3, 9)
    shapes = {"stay": 0, "gone": None, "one": 1, "two": 2, "three": 3, "apart": 5}
    for mode, width in shapes.items():
        h = sha256()
        tab = {rule: Counter() for rule in ("keep", "now", "1", "2", "3")}
        for value in range(1 << n):
            bits = format(value, "0%db" % n)
            for offset in range(n if width else 1):
                wire = []
                for i, x in enumerate("0" * 12 + bits + "0"):
                    t = 12 * (i + 1)
                    if i < 12:
                        far = i < 6
                    elif width is None:
                        far = True
                    else:
                        far = i < 12 + n and (
                            i - 12 - offset in (0, 2)
                            if width == 5
                            else offset <= i - 12 < offset + width
                        )
                    wire.append([t - int(x), t + 5 * far])
                for mode_id, stats in tab.items():
                    actual = list(replay(wire, mode_id))
                    h.update(json.dumps(actual, separators=(",", ":")).encode())
                    if mode_id == "keep":
                        base = actual
                    stop = any(
                        actual[i - 1][0][1] > actual[i][0][1]
                        for i in range(12, len(actual))
                    )
                    stats["days"] += 1
                    stats["early"] += bool(value)
                    stats["withdraw"] += stop
                    stats["missed"] += bool(value and not stop)
                    stats["dependent"] += bool(stop and mode == "gone")
                    end = lambda r: max(s[-1] for s in r[-1])
                    stats["end_change"] += end(actual) - end(base)
                    stats["later_end"] += end(actual) > end(base)
                    harm = loss = False
                    both = saving = True
                    for s, k in enumerate("ab"):

                        def spans(l):
                            return [v[s][4] - v[s][0] for v in l]

                        old, new = spans(base), spans(actual)
                        if mode_id == "now":
                            assert sum(new[8:12]) > sum(old[8:12]) and max(
                                new[8:12]
                            ) >= max(old[8:12])
                        for name, f in (
                            ("time", sum),
                            ("worst", max),
                            ("late", lambda a: len([v for v in a if v >= 5])),
                        ):
                            delta = f(old) - f(new)
                            harm |= delta < 0
                            stats[k + "_" + name] += f(new)
                            stats[k + "_saved_" + name] += delta
                            if name != "time":
                                both &= delta >= 0
                        both &= sum(new) < sum(old)
                        saving &= (
                            sum(new) < sum(old) if s == 0 else sum(new) <= sum(old)
                        )
                        slower = sum(a < b for a, b in zip(old, new, strict=True))
                        loss |= bool(slower)
                        stats[k + "_slower"] += slower
                    stats["lost"] += loss
                    stats["harmed"] += harm
                    stats["joint"] += both
                    stats["clean_joint"] += both and not loss
                    stats["clean"] += stop and saving and not loss
        part = report["trials"][mode]
        assert part["digest"] == h.hexdigest()
        assert part["ambiguous"] == (2 ** (n - 1) if width == 1 else 0)
        assert part["totals"] == tab, (mode, tab)
        for k in (1, 2, 3):
            rec = tab[str(k)]
            if width is None:
                assert rec["clean"] == sum(comb(n, i) for i in range(k, n + 1))
            elif width < k or (width == 5 and k > 2):
                assert rec["withdraw"] == rec["lost"] == 0
            else:
                assert rec["lost"] > 0
        print(mode, n, tab["1"]["days"], "costs and timelines verified")
    expected = min(sum(comb(n, i) for i in range(k, n + 1)) for k in (1, 2, 3)) >= (
        1 << (n - 1)
    )
    assert report["passed"] == expected == all(report["tests"].values())


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    for file in sys.argv[1:]:
        check(file)
