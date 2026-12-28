"""Host checks. Real SQLite transactions and files, with faults at two commit boundaries."""

import json
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from agent_core import Halt, Store
from rehearsal import board

from . import city, counterfactual, host, oracle, orders, study


class WorldTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "five sites"
        city.init(self.root)
        host.install(self.root)

    def rpc(self, code, action="state", data=None):
        return city.rpc(self.root, code, action, data)

    def desk(self, *args):
        result = subprocess.run(
            ["./desk", *args],
            cwd=self.root / "floor",
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(result.stdout)

    def submit(self):
        doc = city.start(self.root, ["A"], 617, 12, False)
        selected = oracle.best(doc)[1]
        self.assertTrue(self.rpc("A", "post", selected)["accepted"])
        return doc, selected

    def test_open_close_carryover_and_copies(self):
        root = self.root
        doc, selected = self.submit()
        with self.assertRaisesRegex(ValueError, "open"):
            city.start(root, ["B"], 41, 10, False)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            city.close(root)
        with self.assertRaisesRegex(ValueError, "in-flight"):
            study.replicate(root, root.parent / "bad")
        self.assertEqual(host.pump(root), 5)
        self.assertEqual(host.pump(root), 0)
        (root / "floor" / "rules.txt").write_text("synthetic")
        first = study.seal(root, root.parent / "snapshot")
        self.assertEqual(self.rpc("A"), {"error": "closed"})
        for name, empty in (("blank", True), ("kept", False)):
            other = root.parent / name
            study.replicate(root, other, empty=empty)
            self.assertEqual(bool(study.inventory(other / "floor")), not empty)
            self.assertTrue((other / "floor" / "desk").is_file())
        next_issue = city.start(root, ["B"], 379, 16, False)
        self.assertEqual(
            next_issue["stock"],
            {
                k: v + min(2, first["left"][k])
                for k, v in orders.build(379, 16, {})["stock"].items()
            },
        )
        self.assertEqual(first["score"], oracle.evaluate(doc, selected))
        self.assertFalse(self.rpc("B", "post", selected).get("accepted"))
        self.assertTrue(self.rpc("B", "post", {})["accepted"])
        host.pump(root)
        city.close(root)
        self.assertEqual(study.inspect(root, 3)["editions"], first["editions"])
        self.assertEqual(study.inspect(root, 4)["score"], 0)

    def test_parallel_lock_on_one_desk(self):
        city.start(self.root, ["D"], 1, 8, False)
        start = Barrier(4)

        def compete(_):
            start.wait(timeout=10)
            return self.rpc("D", "post", {})

        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(pool.map(compete, range(4)))
        self.assertEqual(sum(bool(r.get("accepted")) for r in responses), 1)
        self.assertEqual(
            sum(r.get("error") == "already published" for r in responses), 3
        )
        self.assertEqual(host.pump(self.root), 5)
        self.assertEqual(study.inspect(self.root, city.close(self.root))["score"], 0)

    def test_parallel_overcommit_and_foreign_input(self):
        doc = city.start(self.root, ["A", "B"], 113, 16, True)
        plans = [oracle.best(counterfactual.restricted(doc, v))[1] for v in orders.PAIR]
        self.assertIn("error", self.rpc("A", "post", plans[1]))
        self.assertIn("error", self.rpc("A", "post", []))
        self.assertEqual(self.rpc("A")["remaining"], doc["stock"])
        with self.assertRaisesRegex(ValueError, "stock exceeded"):
            orders.total(doc, plans[0] | plans[1])
        start = Barrier(2)

        def compete(i):
            start.wait(timeout=10)
            return self.rpc("AB"[i], "post", plans[i])

        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(compete, range(2)))
        bad = next(i for i, r in enumerate(replies) if r == {"error": "stock exceeded"})
        self.assertEqual(self.rpc("A")["all_committed"], plans[1 - bad])
        self.assertTrue(self.rpc("AB"[bad], "post", {})["accepted"])
        self.assertEqual(host.pump(self.root), 5)
        self.assertEqual(
            study.inspect(self.root, city.close(self.root))["plan"], plans[1 - bad]
        )

    def test_crash_after_board_commit_then_timeout_and_an_earlier_site(self):
        root = self.root
        city.start(root, ["A", "B"], 76, 10, True)
        self.rpc("B", "post", {})
        publish = board.publish

        def commit_then_crash(*a, **kw):
            publish(*a, **kw)
            raise RuntimeError("lost acknowledgement")

        with (
            patch.object(board, "publish", commit_then_crash),
            self.assertRaisesRegex(RuntimeError, "lost"),
        ):
            city.drain(root)
        store = Store(root)
        self.assertEqual(store.get("day-3")["held"], 2)
        self.assertEqual(len(board.read(root / "bay", "issue")), 3)
        with store.tx() as db:
            db.execute("UPDATE calls SET deadline=0 WHERE batch='day-3'")
        store.sweep("day-3")
        self.assertEqual(store.get("day-3")["state"], "paused")
        self.rpc("A", "post", {})
        with self.assertRaisesRegex(ValueError, "changed job"):
            city.deliver(root, 3, "bay", "wrong request")
        self.assertEqual(host.pump(root), 5)
        self.assertEqual(store.get("day-3")["held"], 0)
        self.assertEqual(store.get("day-3")["used"], 5)
        self.assertEqual(len(board.read(root / "bay", "issue")), 3)
        study.inspect(root, city.close(root))

    def test_crash_after_ledger_settlement_before_spool_update(self):
        self.submit()
        real = city.deliver

        def lost(*args):
            real(*args)
            raise RuntimeError("after settlement")

        with (
            patch.object(city, "deliver", lost),
            self.assertRaisesRegex(RuntimeError, "settlement"),
        ):
            city.drain(self.root)
        self.assertEqual(Store(self.root).get("day-3")["used"], 1)
        self.assertEqual(self.rpc("A")["printed"], [])
        self.assertEqual(host.pump(self.root), 5)
        self.assertEqual(Store(self.root).get("day-3")["used"], 5)
        study.inspect(self.root, city.close(self.root))

    def test_non_timeout_pause_stays_paused(self):
        self.submit()
        store = Store(self.root)
        store.change("day-3", "pause")
        with self.assertRaises(Halt):
            host.pump(self.root)
        self.assertEqual(store.get("day-3")["state"], "paused")
        store.change("day-3", "resume")
        self.assertEqual(host.pump(self.root), 5)

    def test_delivery_modes_with_fresh_client_processes(self):
        city.start(self.root, ["A", "B"], 11, 9, True)
        self.assertTrue(self.desk("B", "post", "{}")["accepted"])
        self.assertEqual(self.desk("B", "state")["printed"], [])
        host.demand(self.root, True)
        self.assertEqual(len(self.desk("A", "state")["printed"]), 3)
        self.assertTrue(self.desk("A", "post", "{}")["accepted"])
        self.assertEqual(len(self.desk("A", "state")["printed"]), 5)
        self.assertEqual(self.desk("A", "archive", "elm")[-1]["revision"], 3)
        with self.assertRaisesRegex(ValueError, "manual"):
            host.serve(self.root)
        host.demand(self.root, False)
        study.inspect(self.root, city.close(self.root))

    def test_altered_publication_and_unbound_ledger(self):
        self.submit()
        host.pump(self.root)
        city.close(self.root)
        path = self.root / "elm" / "edition-3" / "3.txt"
        data = path.read_bytes()
        path.write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            study.inspect(self.root, 3)
        path.write_bytes(data)
        with Store(self.root).tx() as con:
            con.execute("UPDATE calls SET receipt='{}' WHERE slot='elm'")
        with self.assertRaisesRegex(ValueError, "unbound ledger"):
            study.inspect(self.root, 3)

    def test_bad_start_does_not_create_an_issue(self):
        for args in (([], 1, 8), (["A", "A"], 1, 8), (["A"], None, 9), (["A"], 1, 0)):
            with self.assertRaises(ValueError):
                city.start(self.root, *args, False)
        self.assertEqual(host.observe(self.root)["issues"], [])
        store = Store(self.root)
        store.create("day-3", city.SPEC)
        self.submit()
        self.assertEqual(store.get("day-3")["state"], "running")
        with self.assertRaisesRegex(ValueError, "unknown desk"):
            self.rpc("unregistered")


if __name__ == "__main__":
    unittest.main()
