"""Move a pinned dependency graph between independent local installations.

The receiving host already has the reviewed source files. This format does not
load code, transfer a permit, carry a review, or attempt distributed revocation.
"""

import json
from tempfile import TemporaryDirectory

from agent_core import Halt, Store, dump, sha

from .relay import live, paths, quotes

FORMAT = "agent-core/local-recipes-v1"


def export(lib, key):
    with lib.store.tx() as db:
        linked = lib._link(db, key)
        records = [lib._row(db, node)[1] for node in linked.chain]
    return dump({"format": FORMAT, "root": key, "recipes": records})


def receive(lib, text, *, expected):
    """Import drafts atomically. The expected root comes from the host, not the file."""
    package = json.loads(text)
    if (
        type(package) is not dict
        or set(package) != {"format", "root", "recipes"}
        or package["format"] != FORMAT
        or package["root"] != expected
        or type(package["recipes"]) is not list
        or not package["recipes"]
    ):
        raise Halt("unexpected package")
    records = {}
    needed = set()
    for record in package["recipes"]:
        if (
            type(record) is not dict
            or set(record) != {"program", "parents", "examiner"}
            or record["examiner"] != lib.examiner
            or type(record["parents"]) is not list
        ):
            raise Halt("incompatible record")
        key = sha(record)
        installed = lib.index.get(sha(record["program"]))
        if not installed or installed.descriptor() != record["program"]:
            raise Halt("missing local code")
        parents = record["parents"]
        if key in records or any(
            type(p) is not str or p not in records for p in parents
        ):
            raise Halt("not a closed, ordered graph")
        if tuple(records[p]["program"]["provides"] for p in parents) != installed.needs:
            raise Halt("incompatible parent")
        records[key] = record
        needed.update(parents)
    if set(records) - needed != {expected}:
        raise Halt("unrelated or changed recipe")
    with lib.store.tx() as db:
        for key, record in records.items():
            db.execute(
                "INSERT OR IGNORE INTO capabilities(id,recipe) VALUES(?,?)",
                (key, dump(record)),
            )
            row, stored = lib._row(db, key)
            if stored != record or row["withdrawn"] is not None:
                raise Halt("locally withdrawn or changed")
    return tuple(records)


def review_local(lib, order):
    """Explicit local curator action following an import."""
    for key in order:
        with lib.store.tx() as db:
            kind = lib._row(db, key)[1]["program"]["provides"]
        reviewer = (
            quotes.admission if kind in ("price-rule", "quotes") else live.examine
        )
        lib.review(key, reviewer)


def demo():
    with TemporaryDirectory() as source, TemporaryDirectory() as dest:
        original = Store(source)
        ids = live.seed(live.library(original))
        key = quotes.enroll(original, ids["schedule"])
        sender = quotes.catalog(original)[0]
        world = paths.twins()[1]
        source_result = quotes.receive(
            original, key, "original-run", world, quotes.PIVOT
        )
        package = export(sender, key)
        receiver = quotes.catalog(Store(dest))[0]
        order = receive(receiver, package, expected=key)
        with receiver.store.tx() as db:
            jobs = db.execute("SELECT count(*) FROM batches").fetchone()[0]
            reviews = db.execute("SELECT count(review) FROM capabilities").fetchone()[0]
        try:
            receiver.resolve(
                key, interface="quotes", facts=live.FACTS + ("listed-quotes",)
            )
        except Halt as error:
            if str(error) != "unreviewed capability":
                raise
        else:
            raise AssertionError("a review was imported")
        review_local(receiver, order)
        # The grant here is a new, host-owned grant for the recipient's job.
        result = quotes.receive(receiver.store, key, "consumer", world, quotes.PIVOT)
        if jobs or reviews or result["verdict"] != "proved" or result != source_result:
            raise AssertionError("unexpected transfer")
        return {
            "imported_recipes": len(order),
            "jobs_copied": jobs,
            "same_decision_tree": result["answer"] == source_result["answer"],
            "reviews_copied": reviews,
            "before_review": "blocked",
            "new_verdict": result["verdict"],
            "first_question": result["answer"]["tree"]["ask"],
            "worst": result["answer"]["worst"],
            "physical": result["physical"],
        }


if __name__ == "__main__":
    print(json.dumps(demo(), sort_keys=True, indent=2))
