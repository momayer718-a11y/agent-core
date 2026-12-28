import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agent_core import Halt, Store
from frontiers.kernel.lab import ALLOW, RULES, drive, open_run, snapshot, verify, work
from frontiers.kernel.runtime import Kernel, Rule


class RuntimeTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(tmp.name)
        self.kernel = open_run(self.store)
        self.kernel.install(snapshot(), ALLOW, previous=0)

    def claim(self, k, name):
        return k.claim(k.rules[name].role, name)

    def step(self, k, name):
        t = self.claim(k, name)
        return k.settle(t, work(name, t.packet))

    def test_handoff_blind(self):
        k = self.kernel
        self.assertEqual(self.step(k, "root"), "suspended")
        self.assertEqual(k.inspect()["held"], 0)
        with self.assertRaises(ValueError):
            k.claim("review", "stamp")
        t = self.claim(k, "stamp")
        self.assertEqual(t.packet["context"], {"stamp": "1"})
        t.packet["context"]["stamp"] = "0"
        with self.assertRaises(ValueError):
            k.settle(replace(t, digest="other"), {"answer": 0})
        self.assertEqual(k.settle(t, {"answer": 0}), "review")
        self.assertEqual(k.inspect()["used"], 2)

    def test_aba_and_late_receipt(self):
        k = self.kernel
        self.step(k, "root")
        late = self.claim(k, "stamp")
        k.install(snapshot(stamp="0"), ALLOW, previous=1)
        k.install(snapshot(), ALLOW, previous=2)
        with self.assertRaises(ValueError):
            k.install(snapshot(), ALLOW, previous=1)
        _, state = drive(k, reopen=True)
        self.assertEqual(state["state"], "draining")
        self.assertIsNone(state["proposal"])
        out = {"answer": 1}
        self.assertEqual(k.settle(late, out), "obsolete")
        self.assertEqual(k.settle(late, out), "replay")
        with self.assertRaises(ValueError):
            k.settle(late, {"answer": 0})
        self.assertEqual(k.inspect()["state"], "proposed")
        self.assertEqual(k.inspect()["used"], 9)

    def test_revoke(self):
        k = self.kernel
        drive(k)
        k.install(snapshot(), {**ALLOW, "observed": []}, previous=1)
        self.assertIsNone(k.inspect()["proposal"])
        self.assertEqual(drive(k)[1]["state"], "review")
        k.install(snapshot(), ALLOW, previous=2)
        self.assertEqual(drive(k)[1]["state"], "proposed")

    def test_bad_effect(self):
        for i, request in enumerate(
            (
                {"need": ["private"]},
                {"need": []},
                {"answer": "clear"},
                {"answer": "a", "need": ["stamp"]},
                None,
            )
        ):
            k = open_run(self.store, "bad" + str(i))
            k.install(snapshot(), ALLOW, previous=0)
            self.assertEqual(k.settle(self.claim(k, "root"), request), "review")
            self.assertEqual(k.inspect()["used"], 1)
            self.assertEqual(k.inspect()["live"], ["root"])

    def test_repeated_demand(self):
        k = self.kernel
        self.step(k, "root")
        self.step(k, "stamp")
        self.assertEqual(k.settle(self.claim(k, "root"), {"need": ["stamp"]}), "review")

    def test_cycle(self):
        rules = {
            "root": Rule("a", permits=("other",)),
            "other": Rule("b", permits=("root",)),
        }
        k = Kernel(self.store, "cycle", rules, lambda *_: True, policy="v1")
        k.install(snapshot(), {}, previous=0)
        k.settle(self.claim(k, "root"), {"need": ["other"]})
        self.assertEqual(k.settle(self.claim(k, "other"), {"need": ["root"]}), "review")

    def test_timeout_charge_after_edit(self):
        k = self.kernel
        self.step(k, "root")
        late = self.claim(k, "stamp")
        with patch(
            "agent_core.time.time",
            return_value=self.store.pending("trial")[0]["deadline"] + 1,
        ):
            self.assertEqual(self.store.sweep("trial"), 1)
        self.assertEqual(k.inspect()["state"], "paused")
        k.install(snapshot(stamp="0"), ALLOW, previous=1)
        with self.assertRaises(ValueError):
            k.settle(late, {"answer": 1})
        self.assertEqual(k.settle(late, {"answer": 1}, reconcile=True), "obsolete")
        self.assertEqual(k.inspect()["held"], 0)
        self.store.change("trial", "resume")
        self.assertIn("review", drive(k)[0])

    def test_concurrent_claim(self):
        def take(_):
            try:
                return self.claim(open_run(Store(self.store.root)), "root")
            except (Halt, ValueError):
                return None

        with ThreadPoolExecutor(8) as pool:
            self.assertEqual(sum(bool(t) for t in pool.map(take, range(16))), 1)
        self.assertEqual(self.kernel.inspect()["held"], 1)

    def test_parallel_coalescing(self):
        # Shared child, single concurrency slot. Parents must release their
        # slot while waiting, or the child will starve forever.
        rules = {
            "root": Rule(
                "boss", permits=("a", "b"), required=("a", "b"), replay_prefix=True
            ),
            "a": Rule(
                "first", permits=("source",), required=("source",), replay_prefix=True
            ),
            "b": Rule(
                "second", permits=("source",), required=("source",), replay_prefix=True
            ),
            "source": Rule("reader", ("stamp",)),
        }
        k = Kernel(
            self.store, "join", rules, lambda n, p, a: a == 1, policy="fork", workers=1
        )
        k.install(snapshot(), {"reader": ["stamp"]}, previous=0)
        k.settle(self.claim(k, "root"), {"need": ["a", "b"]})
        for name in ("a", "b"):
            k.settle(self.claim(k, name), {"need": ["source"]})
        self.assertEqual(k.inspect()["ready"], ["source"])
        for name in ("source", "b", "a", "root"):
            k.settle(self.claim(k, name), {"answer": 1})
        self.assertEqual(k.inspect()["used"], 7)
        self.assertEqual(
            k.install(snapshot(stamp="0"), {"reader": ["stamp"]}, previous=1),
            ["a", "b", "root", "source"],
        )
        self.assertEqual(k.inspect()["ready"], ["source"])

    def test_alternate_path_and_dormant_invalidation(self):
        k = Kernel(
            self.store,
            "fast",
            {**RULES, "root": replace(RULES["root"], replay_prefix=True)},
            verify,
            policy="pure",
        )
        k.install(snapshot(), ALLOW, previous=0)
        drive(k)
        k.install(snapshot(observed="1"), ALLOW, previous=1)
        self.assertEqual(drive(k)[0], ["observed", "root"])
        k.install(snapshot(stamp="0", observed="1"), ALLOW, previous=2)
        self.assertEqual(
            drive(k)[0], ["stamp", "root", "report", "root", "review", "root"]
        )
        k.install(snapshot(stamp="0"), ALLOW, previous=3)
        self.assertEqual(drive(k)[0], [])
        k.install(snapshot(), ALLOW, previous=4)
        seq, state = drive(k)
        self.assertIn("observed", seq)
        self.assertEqual(state["proposal"]["proposal"], "clear")

    def test_policy_identity(self):
        with self.assertRaises(ValueError):
            Kernel(self.store, "trial", RULES, verify, policy="drift", cap=50)

    def test_no_dispatch_after_exhaustion(self):
        k = Kernel(self.store, "small", RULES, verify, policy="tiny", cap=1)
        k.install(snapshot(), ALLOW, previous=0)
        self.step(k, "root")
        self.assertIsNone(self.claim(k, "stamp"))
        self.assertEqual(k.inspect()["state"], "paused")


class IntegratedTests(unittest.TestCase):
    def test_hidden_read(self):
        from frontiers.kernel.hidden import study

        result = study()
        self.assertEqual(result["hidden_prefix/route_and_value"], 2)
        self.assertEqual(result["restart/route_only"], 2)
        for test in ("route_only", "route_and_value"):
            self.assertEqual(result[f"declared/{test}"], 0)
            self.assertEqual(result[f"guarded/{test}"], 0)

    def test_opaque_is_refreshed_at_host_boundary(self):
        with TemporaryDirectory() as path:
            k = Kernel(
                Store(path),
                "opaque",
                {"root": Rule("worker", opaque=True)},
                lambda *_: True,
                policy="v1",
            )
            k.install(snapshot(), {}, previous=0)
            k.settle(k.claim("worker", "root"), {"answer": 7})
            self.assertEqual(k.install(snapshot(), {}, previous=1), ["root"])
            self.assertIsNone(k.inspect()["proposal"])

    def test_partial_never_proves_absence(self):
        from frontiers.kernel.batch import study

        limited = study(20, limit=4)
        all_rows = study(20)
        self.assertEqual(limited["inventory"], 0)
        self.assertNotIn("candidate", limited)
        self.assertEqual(all_rows["duplicate"], 4)
        self.assertEqual(all_rows["inventory"], 16)

    def test_answer_duplicate_and_reentry(self):
        from frontiers.kernel.program import pulse

        def program(read, _):
            return read("x", "x", "y")

        self.assertEqual(
            pulse(program, {"answers": {}, "context": {}}), {"need": ["x", "y"]}
        )
        self.assertEqual(
            pulse(program, {"answers": {"x": 1, "y": 2}, "context": {}}),
            {"answer": (1, 1, 2)},
        )
