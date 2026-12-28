"""Regressions for hostile timing, interrupted reads and policy changes."""

import json
import sqlite3
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

from agent_core import Store
from frontiers.compiler.study import Source
from frontiers.context_os import Broker, Snapshot
from frontiers.kernel import batch
from frontiers.kernel.lab import ALLOW, Model, Policy, drive, open_run, snapshot
from frontiers.kernel.runtime import Kernel, Rule, Turn


class Boundaries(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Store(tmp.name)

    def test_fresh_batch_and_full_worker_set(self):
        rules = {
            "root": Rule("boss", permits=("a", "b")),
            "a": Rule("a"),
            "b": Rule("b"),
        }
        k = Kernel(
            self.db, "slots", rules, lambda *_: True, policy="capacity", workers=1
        )
        self.assertEqual(k.inspect()["state"], "needs_source")
        self.assertFalse(k.inspect()["ready"])
        k.install(snapshot(), {}, previous=0)
        k.settle(k.claim("boss", "root"), {"need": ["a", "b"]})
        self.assertEqual(k.inspect()["ready"], ["a"])
        pending = k.claim("a", "a")
        self.assertEqual(k.inspect()["state"], "waiting")
        self.assertEqual(k.inspect()["ready"], [])
        k.settle(pending, {"answer": "done"})
        self.assertEqual(k.inspect()["ready"], ["b"])

    def test_worker_exit_while_verifier_is_running(self):
        # The trusted harness has the receipt. If it did not, it would
        # have to reconcile, never repeat the external operation blindly.
        script = """
import json, os, sys
from dataclasses import asdict
from agent_core import Store
from frontiers.kernel.lab import snapshot
from frontiers.kernel.runtime import Kernel, Rule
k=Kernel(Store(sys.argv[1]),"exit", {"root":Rule("boss")}, lambda *_:os._exit(27),policy="exit")
k.install(snapshot(),{},previous=0)
t=k.claim("boss","root")
print(json.dumps(asdict(t)),flush=True)
k.settle(t,{"answer":True})
"""
        child = subprocess.run(
            [sys.executable, "-B", "-c", script, str(self.db.root)],
            cwd=Path(__file__).resolve().parents[2],
            capture_output=True,
            timeout=20,
            check=False,
        )
        self.assertEqual(child.returncode, 27, child.stderr)
        turn = Turn(**json.loads(child.stdout))
        k = Kernel(
            Store(self.db.root),
            "exit",
            {"root": Rule("boss")},
            lambda n, p, v: v is True,
            policy="exit",
        )
        state = k.inspect()
        self.assertEqual(
            (state["state"], state["used"], state["held"]), ("waiting", 0, 1)
        )
        output = {"answer": True}
        self.assertEqual(k.settle(turn, output), "accepted")
        self.assertEqual(k.settle(turn, output), "replay")
        self.assertEqual(k.inspect()["used"], 1)
        with self.db.tx() as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM graph_gate").fetchone()[0], 0
            )

    def test_reactivate_after_orphaned_failure(self):
        rules = {
            "root": Rule("boss", ("route",), permits=("child",)),
            "child": Rule("worker", ("x",)),
        }
        grants = {"boss": ["route"], "worker": ["x"]}
        k = Kernel(
            self.db,
            "orphan",
            rules,
            lambda n, p, a: a in ("skip", "ok"),
            policy="branch",
        )

        def change(route, epoch):
            return k.install(
                Snapshot("lab", "case", {"route": route, "x": "1"}),
                grants,
                previous=epoch,
            )

        change("on", 0)
        k.settle(k.claim("boss", "root"), {"need": ["child"]})
        late = k.claim("worker", "child")
        self.assertEqual(change("off", 1), ["child", "root"])
        k.settle(k.claim("boss", "root"), {"answer": "skip"})
        self.assertEqual(k.inspect()["state"], "draining")
        self.assertEqual(k.settle(late, {"answer": "bad"}), "obsolete")
        self.assertEqual(k.inspect()["proposal"], "skip")
        change("on", 2)
        k.settle(k.claim("boss", "root"), {"need": ["child"]})
        new = k.claim("worker", "child")
        self.assertNotEqual(new.attempt, late.attempt)
        k.settle(new, {"answer": "ok"})
        k.settle(k.claim("boss", "root"), {"answer": "ok"})
        self.assertEqual(k.inspect()["proposal"], "ok")
        self.assertEqual(k.inspect()["used"], 6)

    def test_prevent_double_control_after_timeout(self):
        k = open_run(self.db)
        k.install(snapshot(), ALLOW, previous=0)
        turn = k.claim("coordinator", "root")
        output = {"need": ["stamp"]}
        body = {
            "attempt": turn.attempt,
            "input": turn.digest,
            "model": "local",
            "output": {"value": output},
            "input_tokens": 0,
            "output_tokens": 0,
            "cost": 1,
        }
        with patch(
            "agent_core.time.time",
            return_value=self.db.pending("trial")[0]["deadline"] + 1,
        ):
            self.db.sweep("trial")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "use kernel"):
            self.db.settle("trial", turn.attempt, body, reconcile=True)
        self.assertEqual(k.inspect()["held"], 1)
        self.assertEqual(k.settle(turn, output, reconcile=True), "suspended")
        k.change("resume")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "use kernel"):
            self.db.change("trial", "finish")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            k.change("finish")
        self.assertEqual(drive(k)[1]["state"], "proposed")
        k.change("finish")
        self.assertEqual(k.inspect()["state"], "finished")
        with self.assertRaisesRegex(ValueError, "closed"):
            k.install(snapshot(), ALLOW, previous=1)

    def test_other_ledger_batches_unaffected(self):
        k = open_run(self.db)
        other = "ungoverned"
        self.db.create(other, k.spec)
        self.db.change(other, "start")
        req = {"stage": "root", "slot": "plain", "revision": 0, "page": 0}
        with self.assertRaisesRegex(sqlite3.IntegrityError, "use kernel"):
            self.db.claim("trial", k.spec, req, "local", 1)
        claim, _ = self.db.claim(other, k.spec, req, "local", 1)
        self.db.settle(
            other,
            claim,
            {
                "attempt": claim,
                "input": self.db.pending(other)[0]["digest"],
                "model": "local",
                "output": {"result": "ok"},
                "cost": 1,
                "input_tokens": 0,
                "output_tokens": 0,
            },
        )
        self.db.change(other, "finish")
        self.assertEqual(self.db.get(other)["state"], "finished")

    def test_racing_edit_and_settlement(self):
        with ThreadPoolExecutor(2) as pool:
            for i in range(12):
                k = open_run(self.db, "race" + str(i))
                k.install(snapshot(), ALLOW, previous=0)
                k.settle(k.claim("coordinator", "root"), {"need": ["stamp"]})
                old = k.claim("stamp", "stamp")
                sync = Barrier(2, timeout=10)

                def edit(sync=sync, k=k):
                    sync.wait()
                    return k.install(snapshot(stamp="0", report="1"), ALLOW, previous=1)

                def reply(sync=sync, k=k, old=old):
                    sync.wait()
                    return k.settle(old, {"answer": 1})

                first, second = pool.submit(edit), pool.submit(reply)
                self.assertEqual(first.result(), ["root", "stamp"])
                self.assertIn(second.result(), ("accepted", "obsolete"))
                steps, state = drive(k)
                self.assertIn("review", steps)
                self.assertEqual(state["proposal"]["proposal"], "review")
                self.assertEqual(
                    (state["held"], state["pending"], state["used"]), (0, 0, 9)
                )

    def test_manifest_comparison_does_not_fetch_dormant_columns(self):
        k = open_run(self.db)
        k.broker = Broker(mode="stream")
        k.install(snapshot(), ALLOW, previous=0)
        drive(k)
        k.install(snapshot(stamp="0"), ALLOW, previous=1)
        drive(k)
        before = dict(k.broker.stats)
        k.install(snapshot(stamp="0", policy="x" * 65536), ALLOW, previous=2)
        self.assertEqual(drive(k)[0], [])
        self.assertEqual(k.broker.stats, before)

    def test_changed_planner_cannot_crash_or_reuse_a_different_contract(self):
        weak = Model(pair_quality=0.57)
        for i, p in enumerate((Policy(model=weak), Policy(alternatives=(weak,)))):
            name = "reliability" + str(i)
            k = open_run(self.db, name, p)
            k.install(snapshot(), ALLOW, previous=0)
            seen, state = drive(k, reopen=True, policy=p)
            self.assertNotIn("stamp", seen)
            self.assertEqual(state["proposal"]["proposal"], "review")
            self.assertEqual(state["proposal"]["evidence"], "unknown")
            self.assertEqual((state["held"], state["pending"]), (0, 0))
            with self.assertRaises(ValueError):
                open_run(self.db, name)

    def test_grouped_and_gated_reopen(self):
        p = Policy(gather=True, gated=True)
        k = open_run(self.db, "group", p)
        k.install(snapshot(), ALLOW, previous=0)
        seq, state = drive(k, reopen=True, policy=p)
        self.assertEqual(seq.count("root"), 3)
        self.assertEqual(state["proposal"]["proposal"], "clear")

    def test_extend_coverage_without_reusing_unknown_as_a_final_answer(self):
        result = batch.report(20)
        for key in ("candidate", "duplicate", "review", "inventory"):
            self.assertEqual(result["extended"][key], result["complete"][key])
        self.assertEqual(result["extended"]["pages"], 8)
        self.assertEqual(result["extended"]["retained"], 2)

    def test_proof_cannot_be_spliced(self):
        src = Source.make("lab", [[(0, 100)], [(1, 101)]])
        q = batch.request("1", batch.document("1", src, 1).values)
        q2 = batch.request("2", batch.document("2", src, 1).values)
        with self.assertRaisesRegex(ValueError, "matching prefix"):
            batch.extend(src, {"1": q}, 1, 2, {"1": batch.proof(q2, 1, 2)}, None)
        k = batch.run(self.db, src, "1")
        k.install(batch.document("1", src, 1), batch.ALLOW, previous=0)
        batch.ordinary(k)
        t = k.claim("lookup", "search")
        self.assertEqual(k.settle(t, {"answer": batch.proof(q, 2, 2)}), "review")
        self.assertEqual(k.inspect()["state"], "review")
