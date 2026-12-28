import json
import unittest
from tempfile import TemporaryDirectory

from agent_core import Halt, Store, dump

from . import transfer
from .relay import live, quotes


class TransferTest(unittest.TestCase):
    def test_complete_reacceptance(self):
        d = transfer.demo()
        self.assertTrue(d["same_decision_tree"])
        self.assertEqual(d["imported_recipes"], 7)
        self.assertEqual((d["jobs_copied"], d["reviews_copied"]), (0, 0))

    def test_pinned_transitive_closure(self):
        with TemporaryDirectory() as src, TemporaryDirectory() as dest:
            lib = live.library(Store(src))
            ids = live.seed(lib)
            target = live.library(Store(dest))
            root = ids["schedule"]
            payload = transfer.export(lib, root)
            things = json.loads(payload)
            entries = things["recipes"]
            direct = json.loads(transfer.export(lib, ids["direct"]))["recipes"]
            for bad in [
                entries[1:],
                entries[::-1],
                entries + entries[-1:],
                entries + direct,
                entries[:-1] + [{**entries[-1], "review": "passed"}],
                entries[:-1] + [{**entries[-1], "parents": []}],
            ]:
                with self.assertRaises(Halt):
                    transfer.receive(
                        target, dump({**things, "recipes": bad}), expected=root
                    )
            with self.assertRaises(Halt):
                transfer.receive(target, payload, expected=ids["alternative"])
            with target.store.tx() as db:
                self.assertEqual(
                    db.execute("select count(*) from capabilities").fetchone()[0], 0
                )
            order = transfer.receive(target, payload, expected=root)
            with self.assertRaises(Halt):
                target.resolve(root, interface="schedule", facts=live.FACTS)
            transfer.review_local(target, order)
            # No claim of automatic revocation in a disconnected copy.
            lib.withdraw(ids["find"], "source only")
            with self.assertRaises(Halt):
                transfer.export(lib, root)
            self.assertEqual(
                target.resolve(root, interface="schedule", facts=live.FACTS).chain,
                order,
            )
            target.withdraw(ids["find"], "local withdrawal")
            with self.assertRaises(Halt):
                transfer.receive(target, payload, expected=root)
            with self.assertRaises(Halt):
                target.resolve(root, interface="schedule", facts=live.FACTS)

    def test_installed_code_required(self):
        with TemporaryDirectory() as src, TemporaryDirectory() as dest:
            store = Store(src)
            ids = live.seed(live.library(store))
            key = quotes.enroll(store, ids["schedule"])
            payload = transfer.export(quotes.catalog(store)[0], key)
            with self.assertRaises(Halt):
                transfer.receive(live.library(Store(dest)), payload, expected=key)
