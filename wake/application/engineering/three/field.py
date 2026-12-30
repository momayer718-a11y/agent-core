"""Prospective trials. The predictor and receiver use separate local processes."""

import argparse
import itertools
import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import policy
import scoring
import workshop
from channel import child

ROOT = Path(__file__).resolve().parent
CHECK = TestCase()


def calibration():
    samples = workshop.old_jobs()
    with TemporaryDirectory() as empty:
        proc = subprocess.run([sys.executable, "-I", "-B", "-S", ROOT/"policy.py"],
                              cwd=empty, input=json.dumps(samples), text=True,
                              capture_output=True, check=True, timeout=60)
        CHECK.assertEqual(proc.stderr, "")
        packet = json.loads(proc.stdout)
    CHECK.assertEqual(packet["old"], {p: "ready" for p in workshop.PORTS})
    return {"old_rows": samples, "policy": packet}


def connect(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=30)
    db.execute("PRAGMA synchronous=NORMAL")
    return db


def last(db, run):
    entry = db.execute("SELECT kind,data FROM notes WHERE run=? ORDER BY seq DESC LIMIT 1",
                       (run,)).fetchone()
    return (entry[0], json.loads(entry[1])) if entry else (None, None)


def store(db, run, stage, value, previous):
    db.execute("BEGIN IMMEDIATE")
    if last(db, run)[0] != previous:
        raise RuntimeError("phase mismatch")
    db.execute("INSERT INTO notes(run,kind,data) VALUES(?,?,?)", (run, stage, policy.encode(value)))
    db.execute("COMMIT")


def _writer(pipe, path, packet):
    with pipe, closing(connect(path)) as db:
        while (msg := pipe.recv()) is not None:
            run, stage, arg = msg
            if stage == "S":
                store(db, run, "S", policy.scope(packet, arg), None)
            elif stage == "P":
                kind, query = last(db, run)
                if kind != "Q":
                    raise RuntimeError("no current request")
                raw, = db.execute("SELECT data FROM notes WHERE run=? AND kind='S'", (run,)).fetchone()
                bound = json.loads(raw)
                rows = policy.predict(packet, bound, query, arg)
                store(db, run, "P", rows, "Q")
            else:
                raise ValueError("invalid instruction")
            pipe.send(stage)


def _receiver(pipe, path):
    with pipe, closing(connect(path)) as db:
        while (msg := pipe.recv()) is not None:
            run, tick, folder, device = msg
            stage, issued = last(db, run)
            if stage != "P" or len(issued) != len(policy.METHODS):
                pipe.send("blocked")
                continue
            port = issued[0]["query"]
            if any(p["tick"] != tick or p["query"] != port for p in issued):
                raise ValueError("inconsistent release")
            # No attempt, even for a held job, until a different connection
            # can read a committed decision. The lab always obtains feedback.
            result = workshop.work(folder, device, port)
            store(db, run, "R", result, "P")
            pipe.send("R")


def _one(db, writer, service, run, order, public, folder, device, summary):
    CHECK.assertEqual(writer.ask(run, "S", public), "S")
    for tick, query in enumerate(order, 1):
        store(db, run, "Q", query, "S" if tick == 1 else "O")
        CHECK.assertEqual(writer.ask(run, "P", tick), "P")
        CHECK.assertEqual(service.ask(run, tick, folder, device), "R")
        stage, outcome = last(db, run)
        CHECK.assertEqual(stage, "R")
        receipt = [{"op": "observe", "id": name+"."+str(tick), "tick": tick, "outcome": outcome}
                   for name in reversed(policy.METHODS)]
        store(db, run, "O", receipt, "R")
    trace = [[step, json.loads(data)] for step, data in db.execute(
        "SELECT kind,data FROM notes WHERE run=? ORDER BY seq", (run,))]
    scoring.score(trace, summary)
    returned = "".join({"ready": "r", "busy": "b"}[value] for step, value in trace if step == "R")
    return ["".join(order), returned, policy.digest(trace)]


def run(packet, progress=None):
    records, summary = [], {}
    with TemporaryDirectory() as base:
        path = Path(base) / "order.sqlite"
        with closing(connect(path)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE notes(seq INTEGER PRIMARY KEY, run INTEGER, kind TEXT, data TEXT);
                CREATE INDEX per_run ON notes(run,seq);
            """)
            serial = 0
            with child(_writer, path, packet) as writer, child(_receiver, path) as service:
                # No P exists. The receiver must not even open this missing directory.
                CHECK.assertEqual(service.ask(0, 1, Path(base)/"absent", "lock"), "blocked")
                CHECK.assertFalse((Path(base)/"absent").exists())
                for device in workshop.KINDS:
                    scores = {}
                    for live, gone in itertools.permutations(workshop.PORTS, 2):
                        for a, b in itertools.product(("before", "inside"),
                                                      ("before", "inside", "released")):
                            with workshop.situation(device, live, gone, a, b) as (folder, visible):
                                trials = []
                                for order in itertools.permutations(workshop.PORTS):
                                    serial += 1
                                    trials.append(_one(db, writer, service, serial, order, visible,
                                                       folder, device, scores))
                            records.append([device, live, gone, a, b, trials])
                        if progress:
                            progress(serial)
                    summary[device] = scoring.finish(scores)
            CHECK.assertEqual(serial, 3456)
            CHECK.assertEqual(db.execute("SELECT count(*) FROM notes").fetchone()[0], 17*serial)
            CHECK.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
    return {"runs": records, "scores": summary}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "measure"))
    if parser.parse_args().mode == "freeze":
        print(json.dumps(calibration(), sort_keys=True, indent=2))
    else:
        frozen = json.loads((ROOT/"FROZEN.json").read_text(encoding="utf-8"))
        print(policy.encode(run(frozen["policy"])))
