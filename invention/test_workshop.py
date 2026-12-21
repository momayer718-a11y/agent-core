import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from agent_core import Halt, Store

from .host import Stale, Workspace
from .learn import fit, follow
from .lookahead import Rule, compile_method
from .methods import oak
from .session import Rehearsal, contract, example
from .theatre import World, suite
from .trial import trial


class Replay(TestCase):
    def test_challenge_and_reopen(self):
        result = example()
        self.assertEqual(result["draft"]["state"], "unknown")
        self.assertTrue(result["challenge"]["refuted"])
        self.assertEqual(result["revised"]["claims"], [7, 24])
        self.assertEqual(result["revised"]["state"], "verified")
        self.assertEqual(result["extra_batches_after_reopen"], 0)
        self.assertEqual(result["held"], 0)
        self.assertEqual(result["charged"], 56)

    def test_different_process_no_sensor(self):
        script = """
import json
import sys
from agent_core import Store
from invention.session import contract,Workspace,Rehearsal,version,baseline,oak,lookahead,World
w=World("rehearsal",tuple("ABCDEFGH"),(7,24))
c=contract(w.items)
book=Workspace(Store(sys.argv[1]),"resume",c,lambda:c)
def invalid(q): raise AssertionError("replay reached sensor")
a=Rehearsal(book,w.items,w.read if sys.argv[2]=="start" else invalid)
initial=a.attempt("pairs",version(baseline),baseline.pairs)
more=a.challenge(initial)
final=a.attempt("new",version(oak,lookahead),oak.solve,lookahead.Rule(("above-1/2","same")))
print(json.dumps([initial,more,final,book.store.get("resume")["used"]],sort_keys=True))
"""
        with TemporaryDirectory() as folder:
            traces = [
                subprocess.check_output(
                    [sys.executable, "-B", "-c", script, folder, stage],
                    cwd=Path(__file__).resolve().parents[1],
                    timeout=20,
                )
                for stage in ("start", "restore")
            ]
            self.assertEqual(*traces)
            self.assertEqual(json.loads(traces[0])[-1], 56)

    def test_binding_and_false_authority(self):
        with TemporaryDirectory() as root:
            store = Store(root)
            c = contract(("a", "b"), share=False)
            h = Workspace(store, "s", c, lambda: c)
            m = h.offer("actor", "v1", {})
            other = h.offer("actor2", "v1", {})
            with self.assertRaises(ValueError):
                h.offer("actor", "v2", {})
            for value in [
                replace(c, goal="other"),
                replace(c, epoch=2),
                replace(c, snapshot="s2"),
            ]:
                with self.assertRaises(ValueError):
                    Workspace(store, "s", value, lambda live=value: live)
            with self.assertRaises(Halt):
                h.observe("missing", [1], 1, lambda x: [False])
            ref, r = h.observe(m, [1], 1, lambda x: [False])
            with self.assertRaises(Halt):
                h.assess(other, [], [ref], lambda: "false")
            second, _ = h.observe(other, [1], 1, lambda x: [False])
            self.assertNotEqual(ref, second)
            self.assertEqual(store.get("s")["used"], 2)
            self.assertEqual(r, [False])
            with self.assertRaises(ValueError):
                Rehearsal(h, ("a",), lambda q: ())

    def test_budget_stale_and_interrupted(self):
        with TemporaryDirectory() as root:
            c = contract(("a", "b"), allowance=1)
            store = Store(root)
            live = [c]
            h = Workspace(store, "x", c, lambda: live[0])
            code = h.offer("actor", "v1", {})

            def revoke(_):
                live[0] = replace(c, epoch=2)
                return [False]

            with self.assertRaises(Stale):
                h.observe(code, [1], 1, revoke)
            with self.assertRaises(Stale):
                h.observe(code, [1], 1, lambda _: self.fail("no access"))
            self.assertEqual(store.get("x")["used"], 1)
            g = Workspace(store, "y", c, lambda: c)
            key = g.offer("m", "1", {})
            with self.assertRaises(Halt):
                g.observe(key, [1, 2], 2, lambda _: self.fail("no permission"))
            self.assertEqual(store.get("y")["state"], "paused")
            with self.assertRaises(ValueError):
                Workspace(
                    store, "z", replace(c, advance=1), lambda: replace(c, advance=1)
                )
            a = Workspace(store, "w", c, lambda: c)
            key = a.offer("m", "1", {})
            with self.assertRaises(ZeroDivisionError):
                a.observe(key, [1], 1, lambda _: 1 / 0)
            with self.assertRaises(Halt):
                a.observe(key, [1], 1, lambda _: self.fail("must reconcile"))
            self.assertEqual(len(store.pending("w")), 1)
            self.assertEqual(store.get("w")["held"], 1)

    def test_sharing_and_review(self):
        with TemporaryDirectory() as root:
            c = contract(("a", "b"))
            store = Store(root)
            h = Workspace(store, "shared", c, lambda: c)
            a = h.offer("m", "v1", {})
            b = h.offer("n", "v1", {})
            first = h.observe(a, [1], 1, lambda _: [True])
            second = h.observe(b, [1], 1, lambda _: self.fail("reuse"))
            self.assertEqual(first, second)
            h.assess(a, [1], [first[0]], lambda: "ok")
            with self.assertRaises(Halt):
                h.assess(a, [1], [first[0]], lambda: "changed")
            self.assertEqual(store.get("shared")["used"], 1)


class Prediction(TestCase):
    def test_deny_speculation(self):
        w = next(iter(suite("dev")))
        record = follow(w, Rule(()), allow=False)
        self.assertEqual(record["replay"]["guessed"], 0)
        self.assertEqual(record["rounds"], 1)
        self.assertFalse(record["replay"]["extra"])

    def test_continuation_on_wrong_branch_is_discarded(self):
        # This intentionally performs a different next operation in each branch.
        def program(items, ask):
            if ask([items])[0]:
                a = ask([items[:1]])[0]
                b = ask([items[1:]])[0]
                return [x for x, y in ((items[:1], a), (items[1:], b)) if y]
            ask([()])
            return []

        w = World("pair", ("a", "b"), (1,))
        meter = {}
        runner = compile_method(program, Rule(()), meter, advance_allowed=True)
        data, log, answer = trial(w, runner, keep=True)
        self.assertEqual(answer, (1,))
        self.assertEqual(data.status, "verified")
        self.assertEqual(meter["extra"], 1)
        self.assertGreater(meter["wrong"], 0)
        self.assertTrue(all(w.read([q])[0] == y for q, y in log.rows))

    def test_rehearsed_rule_and_external_truth(self):
        rule, evidence = fit()
        self.assertEqual(rule.conditions, ("above-1/2", "same"))
        self.assertEqual(evidence["candidates"], 250)
        for w in list(suite("dev"))[:9]:
            baseline_result = trial(w, oak.solve)
            for plan in (rule, Rule(None), Rule(())):
                outcome = follow(w, plan)
                self.assertEqual(outcome["status"], "verified")
                self.assertEqual(
                    outcome["asked"] - baseline_result["asked"],
                    outcome["replay"]["extra"],
                )
        with self.assertRaises(ValueError):
            compile_method(oak.solve, rule, {}, width=50)
