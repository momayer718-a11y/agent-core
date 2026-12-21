"""Fit on the separate development rehearsals. Never fit on confirmation."""

import json

from .lookahead import Rule, compile_method, learn
from .methods import oak
from .theatre import suite
from .trial import trial


def fit(penalty=15):
    rows = []
    for w in suite("dev"):
        result, record, _ = trial(w, oak.solve, keep=True)
        if result.status != "verified":
            raise AssertionError("cannot teach from an unverified answer")
        rows.append((len(w.items), record.rows))
    return learn(rows, penalty)


def follow(w, rule, width=32, allow=True):
    meters = {}
    f = compile_method(oak.solve, rule, meters, width=width, advance_allowed=allow)
    r = trial(w, f)
    r["replay"] = meters
    return r


def summary(results):
    return {
        "cases": len(results),
        "certified": sum(r["status"] == "verified" for r in results),
        **{k: sum(r[k] for r in results) for k in ("asked", "rounds", "entries")},
        **{
            k: sum(r["replay"][k] for r in results)
            for k in ("passes", "logical", "guessed", "wrong", "extra")
        },
    }


def dev():
    rule, fit_result = fit()
    return {
        "rule": rule.conditions,
        "training": fit_result,
        "dev": {
            name: summary([follow(w, r) for w in suite("dev")])
            for name, r in (
                ("wait", Rule(None)),
                ("always", Rule(())),
                ("learned", rule),
            )
        },
    }


if __name__ == "__main__":
    print(json.dumps(dev(), sort_keys=True, indent=2))
