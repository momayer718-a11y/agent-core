"""Recreate timing with a discrete queue and independently audit all ledgers."""

import json
import sys
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from pathlib import Path


@lru_cache(None)
def serve(early, light, delay, far):
    arrivals = [-early, far * 5]
    send = [delay - early, far * 5]
    start = [None, None]
    pending = [2 - light, 2]
    t = min(send)
    if send[0] == send[1]:
        t += 2
    while any(pending):
        which = next(
            (
                j
                for j in sorted([1, 0], key=lambda j: send[j])
                if send[j] <= t and pending[j]
            ),
            None,
        )
        if which is not None:
            if start[which] is None:
                start[which] = t
            pending[which] -= 1
        t += 1
    return [
        [arrivals[j], delay * (1 - j), send[j], start[j], start[j] + [2 - light, 2][j]]
        for j in (0, 1)
    ]


def chronology(letters, cut, treatment, model, move):
    seen = False
    result = []
    for i, flag in enumerate([False] * 8 + letters + [False]):
        a = flag and treatment != "short"
        if treatment == "rotate" and 8 <= i < len(letters) + 8:
            b = letters[i - 9]
        else:
            b = flag and treatment != "early"
        if model == "now":
            seen = False
        local = serve(int(a), int(b), 2 * seen, i < 3 or (i >= cut and move))
        seen = (seen and model == "keep") or (local[0][-1] >= local[0][0] + 4)
        result.append(
            [
                [12 * (i + 1) + val if n != 1 else val for n, val in enumerate(row)]
                for row in local
            ]
        )
    return result


def cost(old, test):
    ans = Counter(days=1)
    clean = joint = True
    for side in (0, 1, 2):

        def series(rows):
            if side == 2:
                return [z[0][-1] - (12 * i + 10) for i, z in enumerate(rows)]
            return [r[side][4] - r[side][0] for r in rows]

        a, b = series(old), series(test)
        k = ["a", "b", "source"][side]
        if side != 2:
            ans[k + "_slower"] = sum(i < j for i, j in zip(a, b, strict=True))
        for field, fun in (
            ("work" if side == 2 else "time", sum),
            ("worst", max),
            ("late", lambda v: len([i for i in v if i > (6 if side == 2 else 4)])),
        ):
            ans[k + "_" + field] = fun(b)
            ans[k + "_saved_" + field] = fun(a) - fun(b)
            if side != 2:
                joint &= fun(a) > fun(b) if field == "time" else fun(a) >= fun(b)
                clean &= fun(a) >= fun(b)
    delta = max(y[-1] for y in test[-1]) - max(y[-1] for y in old[-1])
    ans.update(
        harmed=int(not clean),
        joint=int(joint),
        later_end=int(delta > 0),
        end_change=delta,
        clean_joint=int(joint and ans["a_slower"] + ans["b_slower"] == 0),
    )
    return ans


def check(file):
    data = json.loads(Path(file).read_bytes())
    p, q = data["size"]
    cut = 8 + p
    for name, row in data["stats"].items():
        h = sha256()
        ledger = {}
        eligible = lost = mistakes = proper = paid = 0
        for i in range(1 << (p + q)):
            pattern = [v == "1" for v in format(i, f"0{p + q}b")]
            jobs = {
                (rule, j): chronology(pattern, cut, name, rule, j)
                for rule in ("carry", "keep", "now")
                for j in range(2)
            }
            ok = cost(jobs["now", 0][cut - 4 : cut], jobs["keep", 0][cut - 4 : cut])[
                "joint"
            ]
            eligible += ok
            for (rule, j), rows in jobs.items():
                h.update(json.dumps(rows, separators=(",", ":")).encode())
                cmp = cost(jobs["keep", j], rows)
                key = "gone" if j else "stay"
                ledger.setdefault(key + "_" + rule, Counter()).update(cmp)
                if rule == "carry":
                    if ok:
                        ledger.setdefault("eligible_" + key, Counter()).update(cmp)
                    if not j:
                        lost += int(cmp["a_slower"] + cmp["b_slower"] > 0)
                        mistakes += any(v[0][1] == 0 for v in rows[4:])
            if name == "coupled" and ok and any(pattern[p:]):
                index = cut + pattern[p:].index(True)
                same, moved = (jobs["carry", j] for j in range(2))
                assert [v[0] for v in same[:index]] == [v[0] for v in moved[:index]]
                assert (
                    same == jobs["keep", 0]
                    and moved[: index + 1] == jobs["keep", 1][: index + 1]
                )
                assert [r[index][0][4] - r[index][0][0] for r in (same, moved)] == [
                    4,
                    3,
                ]
                assert [r[index + 1][0][1] for r in (same, moved)] == [2, 0]
                assert all(v[0][1] == 0 for v in moved[index + 1 :])
                assert (
                    serve(0, 1, 2, False)[0][-1] == 3
                    and serve(0, 0, 2, False)[0][-1] == 4
                )
                paid += 1
                proper += 1
        assert row["digest"] == h.hexdigest() and ledger == row["totals"]
        counts = row["counts"]
        assert (eligible, mistakes, lost) == (
            counts["eligible"],
            counts["false_stop"],
            counts["loss"],
        )
        if name == "coupled":
            assert (
                proper == counts["passed"] == paid and counts["early_alone_free"] == 0
            )
            assert counts["arrival_hurt"] == paid and not counts["material_hurt"]
            assert data["tests"]["rate"] == (proper * 2 >= counts["days"])
        if name == "early":
            assert counts["passed"] == 0 and not lost
        print(name, eligible, mistakes, lost, proper, "all ledgers verified")
    assert all(data["tests"].values()) == data["passed"]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    for path in sys.argv[1:]:
        check(path)
