"""Test advance reallocation with a fixed budget and identical-prefix twins."""

import itertools
import json
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from channel import child
from field import connect, last, store
from foreman import EXITS, STOPS, fixture
from move_policy import ARMS, PORTS, bind, issue
from move_scoring import finish, rows_from_trace, score
from policy import digest
from workshop import KINDS, work

CHECK = TestCase()


def _writer(pipe, path, packet):
    with pipe, closing(connect(path)) as db:
        while (request := pipe.recv()) is not None:
            run, step, data = request
            if step == "S":
                store(db, run, "S", bind(packet, data), None)
            elif step == "P":
                phase, query = last(db, run)
                CHECK.assertEqual(phase, "Q")
                raw, = db.execute("SELECT data FROM notes WHERE run=? AND kind='S'", (run,)).fetchone()
                store(db, run, "P", issue(packet, json.loads(raw), query, data), "Q")
            else:
                raise ValueError("bad instruction")
            pipe.send(step)


def _receiver(pipe, path):
    with pipe, closing(connect(path)) as db:
        while (request := pipe.recv()) is not None:
            run, tick, folder, kind = request
            step, records = last(db, run)
            if step != "P":
                pipe.send("blocked")
                continue
            port = records[0]["query"]
            CHECK.assertEqual([p["id"] for p in records], [a + "." + str(tick) for a in ARMS])
            CHECK.assertTrue(all(p["tick"] == tick and p["query"] == port for p in records))
            outcome = work(folder, kind, port)
            store(db, run, "R", outcome, "P")
            pipe.send("R")


def _trial(db, writer, receiver, run, kind, folder, views, sequence, intervene=None):
    CHECK.assertEqual(writer.ask(run, "S", views), "S")
    for tick, query in enumerate(sequence, 1):
        store(db, run, "Q", query, "S" if tick == 1 else "O")
        CHECK.assertEqual(writer.ask(run, "P", tick), "P")
        if intervene is not None:
            CHECK.assertEqual(last(db, run)[0], "P")
            CHECK.assertEqual(len(sequence), 1)
            intervene()
        CHECK.assertEqual(receiver.ask(run, tick, folder, kind), "R")
        step, outcome = last(db, run)
        CHECK.assertEqual(step, "R")
        replies = [{"op": "observe", "id": a + "." + str(tick), "tick": tick, "outcome": outcome}
                   for a in reversed(ARMS)]
        store(db, run, "O", replies, "R")
    return [[phase, json.loads(data)] for phase, data in db.execute(
        "SELECT kind,data FROM notes WHERE run=? ORDER BY seq", (run,))]


def _twins(db, writer, receiver, serial):
    evidence = []
    for kind in KINDS:
        for live, gone in itertools.permutations(PORTS, 2):
            sides = []
            for late in (False, True):
                with fixture(kind, live, gone, "waiting", "released") as info:
                    folder, views, bypass, sent = info
                    CHECK.assertEqual(sent, [gone])
                    trace = _trial(db, writer, receiver, next(serial), kind, folder,
                                   views, live, bypass if late else None)
                rows_from_trace(trace)
                sides.append(trace)
            CHECK.assertEqual(sides[0][:3], sides[1][:3])
            evidence.append({"kind": kind, "live": live, "gone": gone,
                             "before": sides[0][:3], "kept": sides[0][3:], "broken": sides[1][3:]})
    return evidence


def run(packet, progress=None):
    records, scores = [], {}
    with TemporaryDirectory() as base:
        path = Path(base) / "moves.sqlite"
        with closing(connect(path)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE notes(seq INTEGER PRIMARY KEY, run INTEGER, kind TEXT, data TEXT);
                CREATE INDEX per_run ON notes(run,seq);
            """)
            serial = itertools.count(1)
            with child(_writer, path, packet) as writer, child(_receiver, path) as receiver:
                CHECK.assertEqual(receiver.ask(0, 1, Path(base)/"absent", "file"), "blocked")
                for kind in KINDS:
                    summary = {}
                    for live, gone in itertools.permutations(PORTS, 2):
                        for stop, cut in itertools.product(STOPS, EXITS):
                            group = []
                            with fixture(kind, live, gone, stop, cut) as info:
                                folder, views, _, sent = info
                                for seq in itertools.permutations(PORTS):
                                    trace = _trial(db, writer, receiver, next(serial), kind,
                                                   folder, views, seq)
                                    score(trace, summary)
                                    returned = "".join(r[0] for step, r in trace if step == "R")
                                    group.append(["".join(seq), returned, digest(trace)])
                            records.append([kind, live, gone, stop, cut, sent, group])
                        if progress:
                            progress(len(records) * 6)
                    scores[kind] = finish(summary)
                twins = _twins(db, writer, receiver, serial)
            CHECK.assertEqual(next(serial) - 1, 864 + 24)
            CHECK.assertEqual(db.execute("SELECT count(*) FROM notes").fetchone()[0], 13*864 + 5*24)
            CHECK.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
    return {"runs": records, "scores": scores, "twins": twins}
