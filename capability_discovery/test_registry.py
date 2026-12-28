"""Synthetic checks with the real store, catalog, approved parents and frozen authors."""

import json
import unittest
from dataclasses import replace
from tempfile import TemporaryDirectory

from agent_core import Halt, Store
from inheritance.catalog import Catalog
from inheritance.relay import quotes

from . import bridge, desk, fees, gateway, handoff, oracle, passes, registry


class RegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.store = handoff.prepare(cls.tmp.name)
        cls.bindings = {k: registry.enroll(cls.store, k) for k in registry.ROUTES}
        cls.lib, cls.programs = registry.catalog(Store(cls.tmp.name))

    def test_reviews_persist_for_both_nodes_on_both_paths(self):
        with self.store.tx() as db:
            for name, b in self.bindings.items():
                for key, parent in ((b.callback, b.parent), (b.root, b.callback)):
                    row = db.execute(
                        "select recipe,review from capabilities where id=?", (key,)
                    ).fetchone()
                    recipe, report = map(json.loads, row)
                    self.assertEqual(recipe["parents"], [parent])
                    self.assertEqual(report["capability"], key)
                    self.assertEqual(report["checked"], 8)
                    self.assertEqual(report["scope"], "synthetic red/blue")
                    self.assertEqual(len(report["evidence"]), 64)
                    self.assertTrue(recipe["program"]["review_version"])
        for name, binding in self.bindings.items():
            self.assertEqual(registry.enroll(Store(self.tmp.name), name), binding)

    def test_separate_parent_calls_on_changed_offers(self):
        # New quote changes a leaf in the blue world. Neither admission nor a
        # previous handoff can supply a valid cached answer for this set.
        for name, binding in self.bindings.items():
            for site in ("red", "blue"):
                job = {
                    **passes.fixture(),
                    "desk": site,
                    "offers": [*map(list, quotes.PIVOT), [7, 1, 1, 11]],
                }
                table = oracle.labels(desk.issued(passes.envelope(job), desk.scenes()))
                trace = []
                run = registry.resolve(
                    self.lib, binding, site=site, facts=gateway.TERMS, trace=trace
                )
                self.assertTrue(passes.validate(job, table, run(job)))
                self.assertEqual(
                    trace[:3], [binding.root, binding.callback, binding.parent]
                )
                other = self.bindings["fog" if name == "fern" else "fern"]
                self.assertNotIn(other.parent, trace)
                self.assertEqual(trace.count(binding.parent), 1)

    def test_scope_and_alias_fail_closed(self):
        for name, b in self.bindings.items():
            with self.assertRaisesRegex(Halt, "unsupported contract"):
                registry.resolve(self.lib, b, site="red", facts=())
            with self.assertRaisesRegex(Halt, "unapproved scope"):
                registry.resolve(self.lib, b, site="other", facts=gateway.TERMS)
            with self.assertRaisesRegex(Halt, "unexpected binding"):
                registry.resolve(
                    self.lib,
                    replace(b, callback=b.root),
                    site="red",
                    facts=gateway.TERMS,
                )
            trace = []
            run = registry.resolve(
                self.lib, b, site="red", facts=gateway.TERMS, trace=trace
            )
            job = passes.fixture()
            with self.assertRaisesRegex(Halt, "wrong desk"):
                run({**job, "desk": "blue"})
            with self.assertRaisesRegex(ValueError, "invalid card"):
                run({**job, "passes": [{"upfront": True, "fees": [1] * 4}]})
            self.assertEqual(trace, [])
            callback, _ = self.programs[name]
            linked = self.lib.resolve(
                b.callback,
                interface=callback.provides,
                facts=gateway.TERMS,
                trace=trace,
            )
            with self.assertRaisesRegex(Halt, "wrong desk alias"):
                linked.run("not-approved", passes.envelope(job))
            with self.assertRaisesRegex(Halt, "unknown desk"):
                linked.run(b.parent[:10], {**passes.envelope(job), "desk": "green"})
            self.assertNotIn(b.parent, trace)

    def test_interface_and_passing_review_do_not_authorize_new_version(self):
        # A host can install and separately review another version. The old
        # bridge must still reject it, even with the same interface and behavior.
        different = replace(fees.frozen(self.store)[1], review_version="other-checker")
        expanded = Catalog(
            self.store, (*self.lib.index.values(), different), self.lib.examiner
        )
        parent = expanded.draft(different)
        expanded.review(parent, fees.validate)
        self.assertNotEqual(parent, bridge.LARCH)
        callback, _ = self.programs["fog"]
        key = expanded.draft(callback, (parent,))
        with self.assertRaisesRegex(Halt, "unapproved parent version"):
            expanded.review(key, lambda plan: registry.examine(plan, bridge.LARCH))
        with self.assertRaisesRegex(Halt, "unreviewed capability"):
            expanded.resolve(key, interface=callback.provides, facts=gateway.TERMS)

    def test_wrong_label_fails_independent_review_despite_same_cost(self):
        binding = self.bindings["fog"]
        linked = self.lib.resolve(
            binding.root, interface=registry.INTERFACE, facts=gateway.TERMS
        )

        def corrupt(job):
            return passes.perturb(job, linked.run(job), "label")

        with self.assertRaisesRegex(Halt, "independent review failed"):
            registry.examine(replace(linked, run=corrupt), binding.parent, child=True)

    def test_reverse_withdrawal_is_also_local(self):
        with TemporaryDirectory() as folder:
            store = handoff.prepare(folder)
            prior = registry.enroll(store, "fern")
            newer = registry.enroll(store, "fog")
            lib, _ = registry.catalog(Store(folder))
            with self.assertRaisesRegex(Halt, "unapproved scope"):
                registry.resolve(
                    lib,
                    replace(newer, parent=prior.root),
                    site="red",
                    facts=gateway.TERMS,
                )
            trace = []
            run = registry.resolve(
                lib, newer, site="red", facts=gateway.TERMS, trace=trace
            )
            lib.withdraw(bridge.LARCH, "reverse intervention")
            with self.assertRaisesRegex(Halt, "withdrawn capability"):
                run(passes.fixture())
            self.assertEqual(trace, [])
            fresh = registry.catalog(Store(folder))[0]
            with self.assertRaisesRegex(Halt, "withdrawn capability"):
                registry.resolve(fresh, newer, site="red", facts=gateway.TERMS)
            surviving = registry.resolve(fresh, prior, site="red", facts=gateway.TERMS)
            job = passes.fixture()
            table = oracle.labels(desk.issued(passes.envelope(job), desk.scenes()))
            self.assertTrue(passes.validate(job, table, surviving(job)))

    def test_forward_withdrawal_live_and_reopened(self):
        report = registry.study()
        self.assertEqual(report["reopened_verified"], 4)
        self.assertEqual(
            report["after_quotes_withdrawal"],
            {
                "fern_blocked": ["existing", "resolve"],
                "fog_verified": ["existing", "resolve"],
            },
        )


if __name__ == "__main__":
    unittest.main()
