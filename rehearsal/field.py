"""Apply frozen decisions to a working board, not the timing simulator."""

import json
from collections import Counter
from contextlib import closing
from dataclasses import replace
from functools import cache
from tempfile import TemporaryDirectory

from agent_core import sha

from . import board, operator_policy, planner
from .forks import copy_database
from .operator_host import orders
from .session import APPLIED, BULLETIN, DROPPED, LATE, exact, observe, open_session
from .world import ACCESS, ACTS, PROOF


def schedules():
    for name, base in [
        ("dead_before", DROPPED),
        ("dead_after", APPLIED),
        ("pending", LATE),
        ("beyond", replace(LATE, resume_after=5)),
    ]:
        yield name, base
        yield name + "_reader", replace(base, snapshot=True)


@cache
def frozen(access, model):
    return planner.synthesize(access, model)


def apply(plan, call):
    log = []
    for _ in range(4):
        action = planner.decide(plan, log)
        if action not in ACTS:
            return action
        reply = call(action)
        log.append((action, observe(action, reply, BULLETIN)))
    return planner.decide(plan, log)


def epoch(path):
    with closing(board.connect(path)) as db:
        return sha(
            [
                tuple(row)
                for row in db.execute(
                    "SELECT type, name, sql FROM sqlite_master ORDER BY type,name"
                )
            ]
        )


def probe(path):
    """Repeat the actual request on a disposable copy. This tests one property only."""
    fork = path / "probe"
    copy_database(path, fork)
    version = epoch(fork)
    for _ in range(2):
        board.publish(fork, BULLETIN)
    rows = board.read(fork, BULLETIN["slot"])
    return version, sum(exact(row, BULLETIN) for row in rows) == 1


def decide(session, policy, *, drop_after_probe=False):
    access = session.access
    original = orders({"field": session})["field"]

    def call(action):
        if len(session.log) >= 4:
            raise AssertionError("over budget")
        return session.request(action)

    if policy == "operator":
        return operator_policy.solve(original, call)
    if policy == "blind":
        return "done" if "receipt" in call("retry") else "defer"
    if policy == "lookup_then_retry":
        if observe("lookup", call("lookup"), BULLETIN) == "exact":
            return "done"
        return "done" if "receipt" in call("retry") else "defer"
    if policy in ("probe", "versioned"):
        model = "practice"
        if access.keyed:
            version, verified = probe(session.path)
            if drop_after_probe:
                with closing(board.connect(session.path)) as db:
                    db.execute("DROP INDEX once_per_request")
            if not verified or (
                policy == "versioned" and version != epoch(session.path)
            ):
                model = "skeptical"
        return apply(frozen(access, model), call)
    return apply(frozen(access, policy), call)


def run_once(schedule, access, policy, *, broken=False, shift=False):
    with (
        TemporaryDirectory() as path,
        open_session(
            path, schedule, access, unique=access.keyed and not broken
        ) as room,
    ):
        decision = decide(room, policy, drop_after_probe=shift)
        outputs = room.finish()
        if (
            outputs["old"] != 1
            or not outputs["intact"]
            or outputs["copies"] != outputs["bound"]
        ):
            raise AssertionError("delivery does not match committed text")
        if decision not in ("done", "defer"):
            raise AssertionError("no terminal decision")
        proof = any(x in PROOF for _, x in room.log)
        return {
            "decision": decision,
            "proof": proof,
            "files": outputs["copies"],
            "log": room.log,
        }


def assess(out):
    copies = out["files"]
    declared = out["decision"] == "done"
    verified = declared and copies == 1 and out["proof"]
    return Counter(
        {
            "trials": 1,
            "correct": int(verified),
            "false_done": int(declared and not verified),
            "defer": int(not declared),
            "one": int(copies == 1),
            "missing": int(not copies),
            "duplicates": int(copies > 1),
            "retries": sum(a == "retry" for a, _ in out["log"]),
        }
    )


def study():
    results = {}
    for suite, policies in [
        (
            "declared",
            (
                "blind",
                "lookup_then_retry",
                "immediate",
                "practice",
                "skeptical",
                "operator",
                "probe",
            ),
        ),
        ("missing_index", ("practice", "skeptical", "operator", "probe")),
        ("index_removed_after_probe", ("probe", "versioned")),
    ]:
        group = {}
        for policy in policies:
            scores = Counter()
            for access in ACCESS:
                if suite != "declared" and not access.keyed:
                    continue
                for _, schedule in schedules():
                    out = run_once(
                        schedule,
                        access,
                        policy,
                        broken=suite == "missing_index",
                        shift=suite == "index_removed_after_probe",
                    )
                    scores.update(assess(out))
            group[policy] = dict(scores)
        results[suite] = group
    return results


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, sort_keys=True))
