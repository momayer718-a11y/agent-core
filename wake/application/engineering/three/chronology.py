"""Five distinct moments behind the same two event rows, on disposable SQLite files."""

import itertools
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from channel import child
from decisionlog import replay

CHECK = TestCase()
STRICT = "SQPRO"
REQUIRES = {"S": "", "Q": "", "P": "SQ", "R": "Q", "O": "PR", "X": ""}


def history(db, case):
    return [(k, json.loads(body)) for k, body in db.execute(
        "SELECT phase,body FROM marks WHERE trial=? ORDER BY seq", (case,))]


def _commit(path, case, step, mode, value, crash):
    with closing(sqlite3.connect(path, timeout=30, isolation_level=None)) as db:
        db.execute("BEGIN IMMEDIATE")
        trace = history(db, case)
        seen = dict(trace)
        official = "".join(k for k, _ in trace if k != "X")
        if any(pre not in seen for pre in REQUIRES[step]):
            return "blocked"
        if step == "S":
            # The negative control reads a result available before this write.
            if value == "peek":
                value = seen.get("R", seen.get("X")) == "busy"
            body = ["A"] if value else []
        elif step == "Q":
            body = "A"
        elif step == "P":
            body = {"op": "predict", "id": "job", "tick": 7, "query": seen["Q"],
                    "input": "a"*64, "version": "b"*64, "proposal": "ready",
                    "hold": seen["Q"] in seen["S"]}
        elif step == "O":
            body = {"op": "observe", "id": "job", "tick": 7, "outcome": seen["R"]}
        else:
            body = "busy"  # R is the public release, X an earlier side channel.
        if step in seen and not (mode == "last" and step == "S"):
            return "same" if body == seen[step] else "conflict"
        if mode == "guard" and step != "X" and not STRICT.startswith(official + step):
            return "blocked"
        db.execute("INSERT INTO marks(trial,phase,body) VALUES(?,?,?)",
                   (case, step, json.dumps(body, sort_keys=True)))
        if crash == "before":
            os._exit(71)
        db.execute("COMMIT")
        if crash == "after":
            os._exit(72)
        return "new"


def _serve(pipe, path, role):
    with pipe:
        while (command := pipe.recv()) is not None:
            case, step, mode, value, crash, race = command
            if step not in role:
                raise ValueError("wrong actor")
            if race:
                pipe.send("ready")
                pipe.recv()
            pipe.send(_commit(path, case, step, mode, value, crash))


def _write(actor, case, step, mode="guard", value=True, expected="new"):
    result = actor.ask(case, step, mode, value, None, False)
    CHECK.assertEqual(result, expected)


def _view(db, case, canonical):
    trace = history(db, case)
    steps = "".join(k for k, _ in trace)
    recorded = [body for k, body in trace if k in "PO"]
    summary = replay(recorded)
    if canonical is not None:
        CHECK.assertEqual(recorded, canonical)
    CHECK.assertEqual(len(summary), 1)
    CHECK.assertEqual(summary[0]["proposal"], "ready")
    CHECK.assertEqual(summary[0]["outcome"], "busy")
    s = steps.rindex("S", 0, steps.index("P"))
    r = min(steps.index(k) for k in "XR" if k in steps)
    phase = "after" if s > r else "advance" if s < steps.index("Q") else "onsite"
    return {"order": steps, "effective_scope": phase, "prediction_before_result": steps.index("P") < r,
            "hold": summary[0]["hold"]}


def _orders(actors, db):
    schedules = []
    canonical = None
    for word in itertools.permutations(STRICT):
        if any(word.index(p) >= word.index(k) for k in word for p in REQUIRES[k]):
            continue
        case = "".join(word)
        for step in word:
            value = "peek" if step == "S" and word.index("R") < word.index("S") else True
            _write(actors[step], case, step, "plain", value)
        if canonical is None:
            canonical = [body for k, body in history(db, case) if k in "PO"]
        row = _view(db, case, canonical)
        for i, step in enumerate(word):
            valid = STRICT[i] == step
            _write(actors[step], "g" + case, step, expected="new" if valid else "blocked")
            if not valid:
                break
        guarded = history(db, "g" + case)
        row["accepted_prefix"] = "".join(k for k, _ in guarded)
        schedules.append(row)
    CHECK.assertEqual(len(schedules), 5)
    return canonical, sorted(schedules, key=lambda item: item["order"])


def _interrupt(path, case, phase, mode, position):
    with child(_serve, path, "SP") as writer:
        writer.pipe.send((case, phase, mode, False, position, False))
        writer.expect_exit(71 if position == "before" else 72)


def _interruptions(actors, db, path, canonical):
    # Lose a proposed pass before it commits. A new writer sees the real result.
    case = "lost_pass"
    _interrupt(path, case, "S", "plain", "before")
    CHECK.assertEqual(history(db, case), [])
    for step in "QRSPO":
        _write(actors[step], case, step, "plain", "peek" if step == "S" else True)
    lost = _view(db, case, canonical)

    safeguarded = []
    for phase, cut in itertools.product("SP", ("before", "after")):
        case = phase + cut
        if phase == "P":
            _write(actors["S"], case, "S", value=False)
            _write(actors["Q"], case, "Q")
        _interrupt(path, case, phase, "guard", cut)
        following = "Q" if phase == "S" else "R"
        _write(actors[following], case, following, expected="blocked" if cut == "before" else "new")
        _write(actors[phase], case, phase, value=False, expected="new" if cut == "before" else "same")
        if cut == "before":
            _write(actors[following], case, following)
        if phase == "S":
            _write(actors["R"], case, "R", expected="blocked")
            for k in "PR":
                _write(actors[k], case, k)
        _write(actors["S"], case, "S", value="peek", expected="conflict")
        _write(actors["O"], case, "O")
        view = _view(db, case, None)
        CHECK.assertEqual(view["order"], STRICT)
        CHECK.assertFalse(view["hold"])
        safeguarded.append({"interrupted": phase, "cut": cut, "order": view["order"],
                            "next_blocked": cut == "before", "hold": view["hold"]})
    return {"plain": lost, "guarded": safeguarded}


def _contests(actors, rival, db):
    outcomes = {}
    for label, votes in (("same", (True, True)), ("different", (False, True))):
        writers = [actors["S"], rival]
        for writer, vote in zip(writers, votes):
            writer.pipe.send((label, "S", "guard", vote, None, True))
        for writer in writers:
            CHECK.assertEqual(writer.take(), "ready")
        for writer in writers:
            writer.pipe.send("go")
        replies = sorted(writer.take() for writer in writers)
        CHECK.assertEqual(replies, ["new", "same"] if label == "same" else ["conflict", "new"])
        initial = history(db, label)
        CHECK.assertEqual(len(initial), 1)
        winner = bool(initial[0][1])
        for step in "QPRO":
            _write(actors[step], label, step)
        _write(rival, label, "S", value=not winner, expected="conflict")
        CHECK.assertEqual(_view(db, label, None)["hold"], winner)
        CHECK.assertEqual(len(history(db, label)), 5)
        outcomes[label] = replies
    return outcomes


def run():
    with TemporaryDirectory() as temp:
        path = Path(temp) / "trace.sqlite"
        with closing(sqlite3.connect(path, isolation_level=None)) as db:
            db.execute("CREATE TABLE marks(seq INTEGER PRIMARY KEY, trial TEXT, phase TEXT, body TEXT)")
            with child(_serve, path, "SP") as writer, child(_serve, path, "QRX") as source, \
                    child(_serve, path, "O") as clerk, child(_serve, path, "S") as rival:
                actors = dict(S=writer, P=writer, Q=source, R=source, X=source, O=clerk)
                canonical, rows = _orders(actors, db)
                interrupted = _interruptions(actors, db, path, canonical)
                races = _contests(actors, rival, db)
                for k, v in zip("SQRSPO", (False, True, True, "peek", True, True)):
                    _write(actors[k], "amended", k, "last", v)
                amended = _view(db, "amended", canonical)
                for k in "XSQPRO":
                    _write(actors[k], "early_copy", k, value="peek" if k == "S" else True)
                side = _view(db, "early_copy", canonical)
                CHECK.assertEqual(amended["effective_scope"], "after")
                CHECK.assertEqual(side["effective_scope"], "after")
            CHECK.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
    return {"common_events": canonical, "schedules": rows, "interruptions": interrupted,
            "contests": races, "last_write": amended, "side_channel": side}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
