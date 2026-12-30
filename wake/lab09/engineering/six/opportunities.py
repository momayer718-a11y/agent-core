"""Closed-form comparison of two successive conflict opportunities."""

from collections import Counter, defaultdict
import audit


def outputs():
    table = defaultdict(Counter)
    for stage in ("dev", "test"):
        stem = "rejoin_"+stage+"_"
        days = audit.read(stem+"days")
        for shard in range(4):
            for r in audit.read(stem+str(shard)):
                i = int(r["opportunity1"])
                j = int(r["opportunity2"])
                if j < 0:
                    continue
                w, p = audit.ordered(days[int(r["case"])])
                assert w[i] == p[i] and w[j] == p[j]
                parts = w[i]+w[j]
                gap = bool(sum(x == "1" and y == "0" for x, y in
                               zip(w[i+1:j], p[i+1:j], strict=True)))
                first, second = i+5, j+5
                a, b = audit.decode(r["type"]), audit.decode(r["lock"])
                assert all(x[1] == 1 for x in a[first+1:second])
                assert (a[second][1] == 1) == (w[i] == w[j])
                assert gap == any(x[1] > 1 for x in b[first+1:second])
                assert b[second][1] == 1
                if w[i] == "1":
                    assert j == i+1 and w[j] == "0"
                table[stage, parts].update(rows=1, lock_clean=not gap, type_clean=w[i] == w[j])
    return {"opportunities.csv": audit.sheet("stage pair rows lock_clean type_clean", [
        [s, k, val["rows"], val["lock_clean"], val["type_clean"]]
        for (s, k), val in sorted(table.items())])}
