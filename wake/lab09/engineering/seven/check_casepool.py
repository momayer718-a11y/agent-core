"""Rebuild the finite audit and counterexamples. No persistent writes."""

from itertools import combinations_with_replacement, product
import json
import subprocess
import sys

from casepool import pool


def require(test, message):
    if not test:
        raise ValueError(message)


def oracle(rows, at, before):
    """Two independent set cuts, then stable filtering, on valid rows."""
    prior = {r["id"] for r in rows if r["at"] < at}
    known = {r["id"]: r["receipt"][0] for r in rows
             if r["receipt"] and r["receipt"][1] < before}
    on_time = {k for k, t in known.items() if t <= at}
    names = [r["id"] for r in rows]
    sets = dict(ready=prior & on_time, late=(prior & known.keys()) - on_time,
                pending=prior - known.keys(), excluded=set(names) - prior)
    return {k: [name for name in names if name in group]
            for k, group in sets.items()}


def letters():
    for key in ("a", "B", "2"):
        for tick in range(3):
            yield dict(id=key, at=tick, receipt=None)
        for t, f, s in combinations_with_replacement(range(3), 3):
            yield dict(id=key, at=t, receipt=[f, s])


def exhaustive():
    alphabet = list(letters())
    require(len(alphabet) == 39, "alphabet")
    snapshot = json.dumps(alphabet)
    audit = []
    for n in range(4):
        good = bad = 0
        for word in product(alphabet, repeat=n):
            rows = list(word)
            distinct = len({r["id"] for r in rows}) == n
            for a, b in product(range(4), repeat=2):
                if distinct:
                    expected = oracle(rows, a, b)
                    require(pool(rows, a, b) == expected, "wrong partition")
                    good += 1
                else:
                    try:
                        pool(rows, a, b)
                    except ValueError:
                        bad += 1
                    else:
                        raise ValueError("duplicate accepted")
                require(tuple(rows) == word, "mutated order")
        require(good + bad == 16 * 39 ** n, "short grid")
        audit.append(dict(length=n, valid=good, duplicate=bad))
    require(json.dumps(alphabet) == snapshot, "mutated cases")
    return audit


def mutants():
    """First distinct single-row witnesses in enumeration order."""
    found = {}
    for r in letters():
        if r["receipt"] is None:
            continue
        t = r["at"]
        f, s = r["receipt"]
        for a, b in product(range(4), repeat=2):
            want = next(k for k, v in oracle([r], a, b).items() if v)
            candidates = {
                "accept_current": t == a and ("pending" if s >= b else
                                              "late" if f > a else "ready"),
                "include_cutoff": t < a and s == b and
                ("ready" if f <= a else "late"),
                "discard_formation_tie": t < a and f == a and s < b and "late",
                "leak_unseen": t < a < f and s >= b and "late",
                "use_audit_as_formation": t < a and f <= a < s < b and "late",
            }
            for name, wrong in candidates.items():
                if wrong and wrong != want and name not in found:
                    found[name] = dict(row=r, at=a, before=b,
                                       expected=want, wrong=wrong)
    require(len(found) == 5, "missing counterexample")
    return found


def reopens():
    rows = [{"id": "u", "at": 1, "receipt": [5, 8]},
            {"id": "m", "at": 0, "receipt": None},
            {"id": "v", "at": 3, "receipt": [4, 8]},
            {"id": "w", "at": 4, "receipt": [5, 6]}]
    child = ("import sys,json\nfrom casepool import pool\n"
             "print(json.dumps(pool(*json.load(sys.stdin))))")
    history = []
    for a, b in ((4, 9), (4, 8), (5, 6), (5, 7), (5, 9), (4, 9)):
        result = subprocess.run(
            [sys.executable, "-S", "-B", "-c", child],
            input=json.dumps([rows, a, b]), capture_output=True,
            check=True, text=True)
        out = json.loads(result.stdout)
        require(out == oracle(rows, a, b), "reopened result")
        history.append(dict(at=a, before=b, result=out))
    return dict(rows=rows, calls=history)


def outputs():
    rows = [dict(id=str(i), at=i % 19, receipt=None if i % 2 else [20, 21])
            for i in range(100000)]
    require(pool(rows, 15, 22) == oracle(rows, 15, 22), "large table")
    result = dict(grid=exhaustive(), witnesses=mutants(),
                  large=len(rows), reopens=reopens())
    return {"casepool.json": json.dumps(result, sort_keys=True, indent=2) + "\n"}


if __name__ == "__main__":
    print(outputs()["casepool.json"], end="")
