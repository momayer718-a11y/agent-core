"""Reachability and timing checks. No scored cases in this file."""
from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
from commit import _append, _locked, check, connect, issue, transaction
from rig import ensure, setup, snapshot, writer
from trial import run


def contest(base, ask, locked):
    root = Path(mkdtemp(dir=base))
    setup(root, [1, 3, 1], "-")
    replies = []

    def between(db, ticket):
        replies.append(ask(root, "contest", "peer"))
        _append(db, ticket, "self")

    with closing(connect(root / "local")) as db:
        t = issue(db, "a")
        if locked:
            ensure(_locked(db, t, between) == "W", "no lock probe")
        else:
            with transaction(db):
                ensure(check(db, t) == "W", "precondition")
            replies.append(ask(root, "contest", "peer"))
            with transaction(db, True):
                _append(db, t, "self")
    replies.append(ask(root, "contest", "peer"))
    actors = [e[1] for e in snapshot(root)["effects"]]
    status = [r[0][0][1] for r in replies]
    ensure(status == (["busy", "present"] if locked else ["ok", "present"]), "lock probe")
    ensure(actors == (["self"] if locked else ["peer", "self"]), "wrong writer order")
    return dict(status=status, actors=actors)


def calibrate(base):
    result = {}
    with writer() as ask:
        result["inside"] = contest(base, ask, True)
        result["released"] = contest(base, ask, False)
        for method in ("old", "split", "tx"):
            blocked = Path(mkdtemp(dir=base))
            setup(blocked, [2, 3, 4], "-")
            ask(blocked, "E", "off")
            with closing(connect(blocked / "local")) as db:
                try:
                    issue(db, "a")
                except ValueError as exc:
                    ensure(str(exc) == "not available", "initial refusal")
                else:
                    raise ValueError("issued despite denial")
            probes = {}
            for label, actions in {
                "normal": "- - - - -", "early": "off - - - -", "late": "- off - - -",
                "lost": "- - lost - retry", "abort": "- - abort - retry",
            }.items():
                row = run(Path(mkdtemp(dir=base)), method, [2, 3, 4], actions.split(), ask)
                log = row["log"]
                ensure(log[0] == ["ticket", 2, 3, 4], "ticket varies")
                ensure([log[i][0] for i in (1, 3, 5)] == ["E", "L", "P"], "barriers")
                ensure(log[1][3] == int(label == "early"), "early")
                ensure(log[3][3] == int(label in ("early", "late")), "late")
                attempts = [e for e in log if e[0] == "result"]
                lost = label in ("lost", "abort")
                ensure(len(attempts) == 1 + lost, "retry budget")
                ensure(all(r[3] == int(method != "old") for r in attempts), "decision reads")
                ensure((attempts[0][2] is None) == lost, "reply channel")
                if lost:
                    ensure(log[5][3] == int(label == "lost"), "commit vs rollback")
                    ensure(attempts[1][2] is not None, "recovery failed")
                n = len(row["final"]["effects"])
                expected = {"normal": 1, "early": int(method == "old"),
                            "late": int(method != "tx"), "lost": 1 + (method == "old"),
                            "abort": 1}
                ensure(n == expected[label], (label, method, n))
                probes[label] = [n, [r[1] for r in attempts]]
            result[method] = dict(probes, initial_denial=True)
    return result


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(calibrate(Path(tmp)), sort_keys=True, indent=2))
