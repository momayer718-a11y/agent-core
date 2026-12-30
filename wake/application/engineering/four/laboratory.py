"""Separate writers, workers and recipient. No scoring intervention is shown to a rule."""

import itertools
import json
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from hardware import PART, connection, initialize, process, received, recipient, warehouse
from observer import decide, encode, fingerprint
from setup_field import project

CHECK = TestCase()
MUTES = ((), (0,), (1,), (0, 1))


def _writer(pipe, path, policy):
    # This function has no routing table, stock history or intervention results.
    with pipe, closing(connection(path)) as db:
        while (packet := pipe.recv()) is not None:
            run, before, views = packet
            card = {key: decide(value, before, policy) for key, value in views.items()}
            entry = [before, fingerprint(views), card]
            db.execute("INSERT INTO decisions VALUES(?,?,?)", (run, before, encode(entry)))
            pipe.send("fixed")


def _commit(db, writer, run, before, rows, projection):
    visible = projection(rows, before)
    CHECK.assertEqual(writer(run, before, visible), "fixed")
    raw, = db.execute("SELECT record FROM decisions WHERE run=? AND before=?",
                      (run, before)).fetchone()
    decision = json.loads(raw)
    CHECK.assertEqual(decision[:2], [before, fingerprint(visible)])
    return decision


def compress(cards):
    """One character per observation boundary. Stars mean both, dashes neither."""
    tracks = {}
    for _, _, card in cards:
        for name, result in card.items():
            paths = tracks.setdefault(name, {})
            for key, members in result["pick"].items():
                if isinstance(members, str):
                    mark = members
                elif len(members) == 1:
                    mark = members[0]
                else:
                    mark = "*" if members else "-"
                paths[key] = paths.get(key, "") + mark
    return tracks


class Direct:
    def move(self, t, demand, local, first, stock):
        schedule = [demand, local] if first == 0 else [local, demand]
        parts = stock("take", [*schedule, demand])
        return parts, parts


def _bits(values):
    return [int(x is not None) for x in values]


def _encode_columns(rows):
    return ["".join(map(str, col)) for col in zip(*rows)]


def _trial(db, stock, accept, writer, serial, case, muted, factory, projection):
    real = not muted
    run = next(serial)
    CHECK.assertTrue(stock("start", case["kind"], case["capacity"], muted))
    link = factory(case)
    rows, cards, audit = [], [], []
    for t in range(1, len(case["demand"]) + 1):
        # Submit even if no request is imminent. The writer is not told which case it is.
        if real:
            cards.append(_commit(db, writer, run, t, rows, projection))
        d, f, n = (int(case[key][t-1]) for key in ("demand", "local", "offers"))
        raw, pieces = link.move(t, d, f, case["first"], stock)
        CHECK.assertEqual(accept(run, t, real, d, pieces, case["first"], case["gate"]), "done")
        effect = received(db, run, t)
        placed = stock("fill", [n]*3)
        rows.append([t, effect, n, *placed[:2]])
        audit.append([*_bits(raw), *_bits(pieces), *placed, effect])
    if real:
        cards.append(_commit(db, writer, run, len(rows)+1, rows, projection))
    columns = _encode_columns(audit)
    checks = db.execute("SELECT tick,part FROM receipts WHERE run=? ORDER BY tick", (run,))
    CHECK.assertEqual(checks.fetchall(), [(i, PART) for i, x in enumerate(columns[-1], 1) if x == "1"])
    return columns, cards


def measure(policy, cases, factory=lambda case: Direct(), projection=project, progress=None):
    """Retain the real trace and three fresh resets with otherwise unchanged workloads."""
    ledger = []
    with TemporaryDirectory() as base:
        path = Path(base) / "record.sqlite"
        initialize(path)
        serial = itertools.count(1)
        with closing(connection(path)) as db, process(warehouse, Path(base)/"stock.sqlite") as stock, \
                process(recipient, path) as accept, process(_writer, path, policy) as writer:
            CHECK.assertEqual(accept(0, 1, True, 1, [PART]*3, 0, "direct"), "blocked")
            CHECK.assertEqual(received(db, 0, 1), 0)
            total_marks = total_deliveries = 0
            for case in cases:
                CHECK.assertEqual(case["capacity"], policy["capacity"])
                CHECK.assertEqual(len({len(case[k]) for k in ("demand", "local", "offers")}), 1)
                CHECK.assertLessEqual(max(map(int, case["offers"])), policy["max_offer"])
                runs = []
                for muted in MUTES:
                    trace, records = _trial(db, stock, accept, writer, serial, case, muted,
                                            factory, projection)
                    if not muted:
                        cards = records
                        total_marks += len(cards)
                    else:
                        CHECK.assertFalse(records)
                        for i in range(3):
                            for offset in (0, 3, 6):
                                original = runs[0][offset+i]
                                expected = "0"*len(original) if i in muted else original
                                CHECK.assertEqual(trace[offset+i], expected)
                    total_deliveries += trace[-1].count("1")
                    runs.append(trace)
                ledger.append({"case": case, "traces": runs, "paths": compress(cards),
                               "seal": fingerprint(cards)})
                if progress:
                    progress(len(ledger))
        # Reopen independently after all actors have closed their connections.
        with closing(connection(path)) as db:
            CHECK.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            CHECK.assertEqual(db.execute("SELECT COUNT(*) FROM receipts").fetchone()[0],
                              total_deliveries)
            CHECK.assertEqual(db.execute("SELECT COUNT(*) FROM decisions").fetchone()[0], total_marks)
            for i, entry in enumerate(ledger):
                result = db.execute("SELECT record FROM decisions WHERE run=? ORDER BY before",
                                    (4*i+1,))
                CHECK.assertEqual(fingerprint([json.loads(x) for x, in result]), entry["seal"])
            CHECK.assertEqual(next(serial), 4*len(ledger)+1)
    return ledger
