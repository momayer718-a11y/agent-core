"""Small host-owned capability catalog on the existing Core store.

A recipe contains no run data and conveys no authority. Only code explicitly
installed by this local host can be linked. This is not a sandbox or a package
loader. Workers receive bounded callbacks, never the catalog or the store.
"""

import json
from dataclasses import dataclass
from inspect import getsource
from types import ModuleType

from agent_core import Halt, dump, sha


@dataclass(frozen=True)
class Installed:
    module: ModuleType
    entry: str
    provides: str
    needs: tuple[str, ...] = ()
    assumptions: tuple[str, ...] = ()
    review_version: str = ""

    def descriptor(self):
        # This experiment uses pure, single-module implementations and stdlib.
        return {
            "module": self.module.__name__,
            "code": sha(getsource(self.module)),
            "entry": self.entry,
            "provides": self.provides,
            "needs": list(self.needs),
            "assumptions": list(self.assumptions),
            **({"review_version": self.review_version} if self.review_version else {}),
        }


@dataclass(frozen=True)
class Linked:
    run: object
    provides: str
    assumptions: frozenset
    chain: tuple[str, ...]


class Catalog:
    """Host-only writes. Reviews and withdrawals are durable and one-way."""

    def __init__(self, store, installed, examiner):
        if not examiner:
            raise ValueError("missing examiner version")
        self.store = store
        self.examiner = examiner
        self.index = {sha(p.descriptor()): p for p in installed}
        with store.tx() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS capabilities(
                id TEXT PRIMARY KEY, recipe TEXT NOT NULL, review TEXT, withdrawn TEXT
                )""")

    @staticmethod
    def _row(db, key):
        row = db.execute("SELECT * FROM capabilities WHERE id=?", (key,)).fetchone()
        if row is None:
            raise Halt("missing capability")
        recipe = json.loads(row["recipe"])
        if sha(recipe) != key:
            raise Halt("changed recipe")
        return row, recipe

    def draft(self, program, parents=()):
        desc = program.descriptor()
        if sha(desc) not in self.index:
            raise Halt("implementation not installed")
        recipe = {"program": desc, "parents": list(parents), "examiner": self.examiner}
        key = sha(recipe)
        with self.store.tx() as db:
            offers = [
                self._row(db, p)[1]["program"]["provides"] for p in recipe["parents"]
            ]
            if offers != desc["needs"]:
                raise Halt("incompatible interfaces")
            db.execute(
                "INSERT OR IGNORE INTO capabilities(id, recipe) VALUES(?,?)",
                (key, dump(recipe)),
            )
            self._row(db, key)
        return key

    def _link(self, db, root, *, reviewing=False, trace=None):
        stack = set()
        linked = {}

        def visit(key):
            if key in stack:
                raise Halt("cycle")
            if key in linked:
                return linked[key]
            stack.add(key)
            row, recipe = self._row(db, key)
            if row["withdrawn"] is not None:
                raise Halt("withdrawn capability")
            if recipe["examiner"] != self.examiner:
                raise Halt("review version changed")
            if not reviewing or key != root:
                if row["review"] is None:
                    raise Halt("unreviewed capability")
                proof = json.loads(row["review"])
                if (
                    proof.get("capability") != key
                    or proof.get("examiner") != self.examiner
                    or proof.get("state") != "passed"
                    or not proof.get("checked")
                ):
                    raise Halt("invalid review")
            desc = recipe["program"]
            impl = self.index.get(sha(desc))
            if not impl or impl.descriptor() != desc:
                raise Halt("implementation unavailable")
            deps = [visit(parent) for parent in recipe["parents"]]
            if tuple(p.provides for p in deps) != impl.needs:
                raise Halt("incompatible interfaces")
            assumptions = frozenset(impl.assumptions).union(
                *(p.assumptions for p in deps)
            )
            fn = getattr(impl.module, impl.entry)

            def call(*args):
                if trace is not None:
                    trace.append(key)
                return fn(*args, *(d.run for d in deps))

            order = dict.fromkeys(x for p in deps for x in p.chain)
            order[key] = None
            stack.remove(key)
            linked[key] = Linked(call, impl.provides, assumptions, tuple(order))
            return linked[key]

        return visit(root)

    def review(self, key, examine):
        """The host selects a trusted, independent examiner. No candidate self-grading."""
        with self.store.tx() as db:
            candidate = self._link(db, key, reviewing=True)
        report = examine(candidate)
        if (
            not isinstance(report, dict)
            or report.get("state") != "passed"
            or type(report.get("checked")) is not int
            or report["checked"] < 1
        ):
            raise Halt("no passing review")
        evidence = dump({**report, "capability": key, "examiner": self.examiner})
        with self.store.tx() as db:
            # Examinations can take time. Check the whole chain again before commit.
            self._link(db, key, reviewing=True)
            row, _ = self._row(db, key)
            if row["review"] is not None and row["review"] != evidence:
                raise Halt("conflicting review")
            db.execute("UPDATE capabilities SET review=? WHERE id=?", (evidence, key))

    def resolve(self, key, *, interface, facts, trace=None):
        with self.store.tx() as db:
            plan = self._link(db, key, trace=trace)
            if plan.provides != interface or not plan.assumptions <= frozenset(facts):
                raise Halt("unsupported contract")

        def checked(*args):
            # Recheck an outstanding handle after a parent has been withdrawn.
            # Domain adapters also check immediately before physical observations.
            with self.store.tx() as db:
                self._link(db, key)
            value = plan.run(*args)
            with self.store.tx() as db:
                self._link(db, key)
            return value

        return Linked(checked, plan.provides, plan.assumptions, plan.chain)

    def withdraw(self, key, why):
        if type(why) is not str or not why.strip():
            raise ValueError("withdrawal needs a reason")
        with self.store.tx() as db:
            row, _ = self._row(db, key)
            if row["withdrawn"] not in (None, why):
                raise Halt("conflicting withdrawal")
            db.execute("UPDATE capabilities SET withdrawn=? WHERE id=?", (why, key))
