import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

from .broker import Broker, Denied, Scope, Snapshot, Stale
from .study import boundaries, example, grant, on_demand, workload


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.doc = example(0)
        self.scope = grant("blind", ("task", "policy", "digest", "memo"))
        self.host = Broker()

    def test_lineage_and_denials_before_lookup(self):
        for mode in Broker.MODES:
            host = Broker(mode=mode)
            host.read(grant("owner", self.doc.values), self.doc, ("task", "memo"))
            before = host.stats["lookups"]
            for names in [
                ("digest",),
                ("memo",),
                ("task", "verdict"),
                (),
                ("unknown",),
            ]:
                with self.assertRaises(Denied):
                    host.read(self.scope, self.doc, names)
            self.assertEqual(host.stats["lookups"], before)

    def test_cycle_or_missing_derivation(self):
        for edges in (
            {"memo": ("digest",), "digest": ("memo",)},
            {"memo": ("missing",)},
        ):
            with self.assertRaises(Denied):
                self.host.read(self.scope, replace(self.doc, sources=edges), ("memo",))

    def test_handoff_revocation_and_independence(self):
        lease = self.host.read(self.scope, self.doc, ("task", "policy"))
        self.assertTrue(self.host.validate(lease, self.scope, example(0, epoch=2)))
        for key, value in (
            ("purpose", "other"),
            ("epoch", 4),
            ("principal", "replacement"),
        ):
            with self.assertRaises(Stale):
                self.host.validate(lease, replace(self.scope, **{key: value}), self.doc)
        with self.assertRaises(Stale):
            self.host.validate(lease, self.scope, example(0, epoch=3))
        with self.assertRaises(Denied):
            self.host.validate(lease, replace(self.scope, allowed={"task"}), self.doc)
        with self.assertRaises(Denied):
            self.host.read(self.scope, example(0, tenant="other"), ("task",))

    def test_changed_source_invalidates_unchanged_derived_text(self):
        owner = grant("owner", self.doc.values)
        lease = self.host.read(owner, self.doc, ("digest",))
        new = replace(self.doc, values={**self.doc.values, "verdict": "changed"})
        with self.assertRaises(Stale):
            self.host.validate(lease, owner, new)
        with self.assertRaises(Stale):
            self.host.validate(
                replace(lease, values=(("digest", "changed"),)), owner, self.doc
            )

    def test_repeated_reads_compare_to_oracle(self):
        b = Broker(capacity=8192)

        def read(i):
            tenant = str(i % 3)
            purpose = "blind" if i % 2 else "editor"
            doc = example(i % 7, epoch=i % 6, tenant=tenant)
            fields = ("task", "policy") if purpose == "blind" else ("task", "verdict")
            scope = grant(purpose, fields, tenant)
            return b.read(scope, doc, fields) == Broker(mode="stream").read(
                scope, doc, fields
            )

        with ThreadPoolExecutor(8) as pool:
            self.assertTrue(all(pool.map(read, range(300))))
        self.assertEqual(b.stats["requests"], 300)

    def test_scope_bytes_and_snapshot_copy(self):
        v = {"x": "证"}
        data = Snapshot("tenant", "doc", v)
        v["x"] = "corrupt"
        s = Scope("tenant", "a", "b", 0, {"x"})
        lease = self.host.read(s, data, ("x",))
        self.assertEqual(lease.values, (("x", "证"),))
        self.assertEqual(self.host.stats["delivered_bytes"], 3)

    def test_tight_cache_counterexample_and_repair(self):
        stats = workload("tight", 4)
        self.assertEqual(
            stats["columns"]["source_bytes"], 6 * stats["view"]["source_bytes"]
        )
        self.assertEqual(stats["packed"]["source_bytes"], stats["view"]["source_bytes"])
        self.assertEqual(len({s["delivered_bytes"] for s in stats.values()}), 1)
        self.assertEqual(set(boundaries(4).values()), {4})

    def test_restart_reverses_demand_advantage(self):
        small, large = on_demand(10), on_demand(75)
        self.assertLess(
            small["restart"]["delivered_bytes"], small["eager"]["delivered_bytes"]
        )
        self.assertGreater(
            large["restart"]["delivered_bytes"], large["eager"]["delivered_bytes"]
        )
        self.assertEqual(small["first_only"]["complete"], 90)
        self.assertEqual(large["restart"]["complete"], 100)

    def test_negative_proof_scope(self):
        from .absence import check, exercises

        negative, variants = exercises(4)
        outcomes = {
            name: check(q, parts, "proof", negative) for name, q, parts in variants
        }
        self.assertEqual(outcomes["irrelevant_change"], ("absent", 0))
        self.assertEqual(outcomes["new_partition_matches"], ("witness", 1))
        self.assertEqual(outcomes["possible_without_match"], ("absent", 1))
        self.assertEqual(outcomes["partial"], ("unknown", 0))
        self.assertEqual(outcomes["revoked"], ("unknown", 0))
        self.assertEqual(outcomes["rule_widens"], ("witness", 1))

    def test_negative_counterexamples(self):
        from .absence import study

        results = study(3)
        modes = results["modes"]
        self.assertEqual(modes["proof"]["wrong"], 0)
        self.assertLess(modes["proof"]["opens"], modes["snapshot"]["opens"])
        self.assertEqual(modes["ttl"]["wrong"], 6)
        self.assertEqual(results["false_absence_if_version_lies"], 3)
