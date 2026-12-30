"""Rebuild rows by stepping starter and finisher, looking backward for precedents."""

import json
import sys
from collections import Counter
from hashlib import sha256
from math import comb
from pathlib import Path


def hardware(a, b, delay, hot):
    submissions = (a + delay, b)

    def begin():
        if a + delay == b:
            # reset, second job, first job
            cursor = b
            for _ in range(2):
                cursor += 1
            yield 1, cursor
            yield 0, cursor + 2
        else:
            for k in sorted(range(2), key=lambda k: submissions[k]):
                yield k, submissions[k]

    finish = last = None
    output = [None, None]
    for k, t in begin():
        reuse = hot and last is not None and last == t - 1
        last = t
        finish = t + 1
        if not reuse:
            finish += 1
        output[k] = [(a, b)[k], (delay, 0)[k], submissions[k], t, finish]
    return output


def policy(history, kind):
    if not history or kind == 2:
        return 0

    def lag(row):
        return row[-1] - row[2]

    common = lag(history[0])
    r = history[-1]
    if lag(r) > 2 * common:
        return common
    if not r[1] or kind in (1, 4):
        return r[1]
    step = 0 if kind == 3 else history[1][0] - history[0][0]
    for distance, h in enumerate(reversed(history[:-1]), 1):
        if not h[1]:
            break
        if kind == 3 or r[0] - h[0] == distance * step:
            return 0 if lag(h) != lag(r) else common
    return r[1]


def run(p, bits, world, kind):
    log = []
    for i, flag in enumerate("0" * 12 + bits + "0"):
        first = 12 * (i + 1)
        a = first - int(flag)
        b = first
        if i < 6 or (i >= 12 + p and world in (1, 3)):
            b += 5
        hot = world in (0, 1) or (world == 4 and i < 12 + p)
        delay = policy([r[0] for r in log], kind)
        log.append(hardware(a, b, delay, hot))
    return log


def fees(base, rows):
    ends = [max(v[4] for v in r[-1]) for r in (base, rows)]
    out = dict(days=1, later_end=int(ends[0] < ends[1]), end_change=ends[1] - ends[0])
    harmed = False
    joint = True
    for j, name in enumerate("ab"):
        prev, now = ([v[j][4] - v[j][0] for v in r] for r in (base, rows))
        out[name + "_slower"] = sum(a > b for a, b in zip(now, prev, strict=True))
        for label, f in [
            ("time", sum),
            ("worst", max),
            ("late", lambda r: sum(x >= 5 for x in r)),
        ]:
            out[name + "_" + label] = f(now)
            d = f(prev) - f(now)
            out[name + "_saved_" + label] = d
            harmed |= d < 0
            joint &= d > 0 if label == "time" else d >= 0
    out.update(
        harmed=int(harmed),
        joint=int(joint),
        clean_joint=int(joint and not out["a_slower"] + out["b_slower"]),
    )
    return out


def check(file):
    saved = json.loads(Path(file).read_bytes())
    p, q = saved["p"], saved["q"]
    assert (p, q) in [(2, 3), (4, 6)]
    total = 1 << (p + q)
    h = sha256()
    account = {
        x: {r: Counter() for r in ("learn", "keep", "now", "mixed", "forget")}
        for x in ("stay", "gone", "plain", "empty", "broken")
    }
    valid = immediate = 0
    for code in range(total):
        bits = format(code, f"0{p + q}b")
        jobs = {}
        for z, (w, methods) in enumerate(account.items()):
            histories = [run(p, bits, z, m) for m in range(5)]
            for r, (k, v) in enumerate(methods.items()):
                rows = histories[r]
                h.update(json.dumps(rows, separators=(",", ":")).encode())
                v.update(fees(histories[1], rows))
                jobs[w, k] = rows
            assert fees(histories[2][8 + p : 12 + p], histories[1][8 + p : 12 + p])[
                "joint"
            ] == (bits[:p].count("1") <= (1 if z in (2, 3) else 2))
            assert histories[1] == histories[4]
        assert jobs["stay", "learn"] == jobs["stay", "keep"]
        assert [r[0] for r in jobs["plain", "learn"]] == [
            r[0] for r in jobs["empty", "learn"]
        ]
        if "1" in bits[:p] and "1" in bits[p:]:
            j = 12 + bits.index("1", p)
            a, b, wrong = (
                [r[0] for r in jobs[w, "learn"]] for w in ("stay", "gone", "broken")
            )
            assert a[:j] == b[:j] and b[: j + 1] == wrong[: j + 1]
            assert a[j + 1][1] == 2 and b[j + 1][1] == wrong[j + 1][1] == 0
            assert a[j][4] - a[j][0] == 3 and b[j][4] - b[j][0] == 4
            assert policy(a[:j] + [b[j]], 0) == 0 and policy(b[:j] + [a[j]], 0) == 2
            assert policy(a[:j], 0) == policy(b[:j], 0) == 2
            # Recode past phase keys only, leaving submission and return times fixed.
            synthetic = [r[:] for r in b[: j + 1]]
            for i in range(12, j):
                synthetic[i][0] = 12 * (i + 1)
            assert policy(synthetic, 0) == 2
            assert all(r[1] == 0 for r in b[j + 1 :])
            if bits[:p].count("1") <= 2:
                valid += 1
                immediate += wrong[j + 1][4] - wrong[j + 1][0] > 4
        else:
            assert jobs["gone", "learn"] == jobs["gone", "keep"]
    assert h.hexdigest() == saved["digest"] and saved["costs"] == account
    assert (
        valid
        == (p + comb(p, 2)) * (2**q - 1)
        == saved["counts"]["warm"]["learn"]["passed"]
    )
    assert saved["counts"]["warm"]["learn"]["operational"] == (2**p - 1) * (2**q - 1)
    assert saved["counter"] == {"identical": valid, "next_hurt": immediate}
    assert saved["counts"]["warm"]["mixed"]["premature"] == (2**p - 2) * 2**q
    assert saved["passed"] == (valid * 4 >= 3 * total)
    print(total, valid, immediate, "station traces, precedents and costs verified")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    for src in sys.argv[1:]:
        check(src)
