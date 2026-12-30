"""Read-only engineering checks. Run with Python 3.11 or later."""

from collections import Counter
from csv import DictReader
import hashlib
from itertools import product
import json
from pathlib import Path
import sys
import unittest


FILES = {
    "PLAN.md": "5cd4f0dddefe7a272de622ca6a9ef57667e60680c49a7ccd36b4004acd862893",
    "REPORT.md": "6918e107b91cf005fd14c1fef06a9426d7a02b9abb31046b63fc21ef5a6ac0f6",
    "comparison.csv": "386959c4db5bb689b5a93bcce92a9317a7b15275b6454425aa32b9a51622d58a",
    "controls.py": "4a2516ab2cb9d25aeb1dd7acb68492a51af3f2669e072b01cc66adf5f036c669",
    "example.py": "007e339947d64bddb3f0cdc3e367996ad11ae31064aae161e175762821d394d2",
    "matrix.csv": "ef79008a4f6c7283b49af361042b4f80ccd2ea5bd208ffd07ef0d156f27e283f",
    "reconcile.py": "cc2d89e5b363c061f915ad55b46b37232bd483e3e954a9544859451fcb314643",
    "test_reconcile.py": "bfd0518a5fc5d631fde582006b989f3a5c68180f9b002452532ab17191237537",
    "transitions.csv": "341f210c02993bb115fd409750d26b6b1f3cc9b7a6c4b59917d11b751d891664",
    "witnesses.json": "5d5f689a40b97bd416668339de1267979c22295624615609feb7613c5e6cf482",
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def oracle(plan, observations):
    """Evaluate each obligation in isolation using a projection of every hit."""
    answer = {}
    for item in sorted(plan, key=lambda row: row["id"]):
        key = item["id"]
        hits = [{k: v for k, v in event.items() if k != "origin"}
                for event in observations if event["id"] == key]
        answer[key] = "unknown" if not hits else "verified" if hits == [item] else "conflict"
    return answer


def exhaust(reconcile):
    ids = ("A", "B")
    targets = ("inbox", "other")
    digests = ("a" * 64, "b" * 64)
    revisions = (1, 2)
    alphabet = [
        dict(id=i, target=t, digest=d, revision=r, origin=o)
        for i, t, d, r, o in product(ids, targets, digests, revisions, ("east", "west"))
    ]
    bad_tails = [dict(alphabet[0], id="C"), dict(alphabet[0], origin="bad origin"),
                 dict(alphabet[0], revision=True)]
    original = [row.copy() for row in alphabet]
    tested = rejected = 0
    for t, d, r in product(targets, digests, revisions):
        plan = [dict(id="B", target=t, digest=d, revision=r),
                dict(id="A", target=targets[0], digest=digests[0], revision=1)]
        prior = [row.copy() for row in plan]
        for length in range(4):
            for word in product(alphabet, repeat=length):
                rows = list(word)
                reference = oracle(plan, rows)
                result = reconcile(plan, rows)
                check(type(result) is dict and tuple(result) == ids and result == reference,
                      "snapshot differs from isolated projections")
                tested += 1
                if length < 3:
                    for bad in bad_tails:
                        try:
                            reconcile(plan, [*rows, bad])
                        except ValueError:
                            rejected += 1
                        else:
                            raise ValueError("invalid tail accepted")
                check(tuple(rows) == word and plan == prior, "input mutation")
        check(alphabet == original, "changed event")
    check((tested, rejected) == (270600, 25368), "wrong enumeration size")
    print("Independent snapshots", tested, "rejected tails", rejected, flush=True)


def state(total, correct):
    if total == 0:
        return "unknown"
    return "verified" if total == correct == 1 else "conflict"


def page_classes(mode):
    """Group a source's truth pages by cardinality and match counts, not by rows."""
    counts = Counter()
    # 0 matches, 1 is misdirected, 2 has the wrong content, 3 is stale.
    for size in (0, 1, 2):
        for page in product(range(4), repeat=size):
            counts[(
                size, page.count(0),
                min(1, size) if mode == "prefix" else size,
                int(page[:1] == (0,)) if mode == "prefix" else page.count(0),
                int(page[:1] in ((0,), (1,))) if mode == "prefix" else
                page.count(0) + page.count(1),
            )] += 1
    check(sum(counts.values()) == 21, "page cardinality")
    return counts


def contribution(mode, phase, group):
    # With both pages present early and later, the fixed modes in this design
    # cannot change either sequence. No stored status from reconcile is used.
    if mode == "missing" or (mode == "late" and phase == "early"):
        return 0, 0, 0, 0, 0
    _, _, size, exact, ignoring_target = group
    factor = 2 if mode == "echo" else 1
    visible = ignoring_target if mode == "alias" else exact
    return (size * factor, visible * factor, ignoring_target * factor,
            1, int(mode in ("live", "late")))


def compare_grid(text, labels, reference):
    rows = list(DictReader(text.splitlines()))
    check(len(rows) == len(reference), "unexpected number of cells")
    for row in rows:
        tag = tuple(row.pop(key) for key in labels)
        check(tag in reference and tuple(int(n) for n in row.values()) == reference.pop(tag),
              ("wrong control cell", tag))
    check(not reference, "missing cells")


def check_controls(files):
    """Multiply weighted independent page classes to recover every table cell."""
    modes = ("alias", "echo", "late", "live", "missing", "prefix")
    states = ("unknown", "verified", "conflict")
    phases = ("early", "review")
    groups = list(product(modes, repeat=2))
    all_modes = ("all", "all")
    tables = {name: page_classes(name) for name in modes}
    decisions, errors, shifts = Counter(), Counter(), Counter()
    for left, right in groups:
        for (a, ca), (b, cb) in product(tables[left].items(), tables[right].items()):
            good = state(a[0] + b[0], a[1] + b[1])
            weight = ca * cb
            outcomes = []
            for phase in phases:
                x = contribution(left, phase, a)
                y = contribution(right, phase, b)
                n, hits, loose, present, attested = (i + j for i, j in zip(x, y))
                status = state(n, hits)
                outcomes.append(status)
                strict = n == hits == 1
                votes = {
                    "omit_target": n == loose == 1,
                    "any_match": hits > 0,
                    "strict": strict,
                    "both_pages": strict and present == 2,
                    "attested": strict and attested == 2,
                }
                if phase == "review":
                    votes["stable_pages"] = strict and present == 2 and "late" not in (left, right)
                if attested == 2:
                    check(status == good, "trusted coverage diverged")
                for group in ((left, right), all_modes):
                    errors[group, phase, good, status] += weight
                    for policy, passed in votes.items():
                        decisions[group, phase, policy, good == "verified", passed] += weight
            for group in ((left, right), all_modes):
                shifts[group, good, *outcomes] += weight

    comparison, matrix, transitions = {}, {}, {}
    for group in groups + [all_modes]:
        factor = 36 if group == all_modes else 1
        for phase in phases:
            for policy in ("omit_target", "any_match", "strict", "both_pages", "attested",
                           "stable_pages"):
                if phase == "early" and policy == "stable_pages":
                    continue
                tp, fn, fp, tn = (decisions[group, phase, policy, good, passed]
                                  for good in (True, False) for passed in (True, False))
                check((tp + fn, fp + tn) == (2 * factor, 439 * factor), "wrong truth totals")
                comparison[*group, phase, policy] = (tp + fn, fp + tn, tp, fn, fp, tn)
            for actual in states:
                matrix[*group, phase, actual] = tuple(errors[group, phase, actual, s] for s in states)
        for actual, early, review in product(states, repeat=3):
            transitions[*group, actual, early, review] = (shifts[group, actual, early, review],)

    check(comparison["live", "live", "review", "strict"] == (2, 439, 2, 0, 0, 439),
          "clean reference")
    check(comparison["all", "all", "review", "stable_pages"] == (72, 15804, 24, 48, 40, 15764),
          "two stable pages")
    check(sum(comparison[a, b, "review", "stable_pages"][4] for a, b in groups
              if "alias" not in (a, b)) == 24, "unflagged truncation")
    check(transitions["all", "all", "conflict", "verified", "conflict"] == (320,),
          "delayed reversals")
    compare_grid(files["comparison.csv"], ("east", "west", "phase", "policy"), comparison)
    compare_grid(files["matrix.csv"], ("east", "west", "phase", "truth"), matrix)
    compare_grid(files["transitions.csv"], ("east", "west", "truth", "early", "review"),
                 transitions)
    print("Both snapshots of 15,876 worlds checked by weighted page counts.", flush=True)


def check_pairs(files, reconcile):
    document = json.loads(files["witnesses.json"])
    pairs = document["pairs"]
    check(set(pairs) == {"late_first", "late_duplicate", "missing_page", "hidden_duplicate",
                         "echo_or_twice", "wrong_projection"}, "pair inventory")
    for label, (x, y) in pairs.items():
        check(x["truth"] != y["truth"], "indistinguishability needs conflicting truths")
        check(x["early"]["rows"] == y["early"]["rows"], "different first reads")
        same_later = x["review"]["rows"] == y["review"]["rows"]
        check(same_later == (not label.startswith("late_")), "witness after delayed read")
        for history in (x, y):
            actual = "".join(history["actual"])
            check(history["truth"] == state(len(actual), actual.count("M")), "true effect")
            for phase in ("early", "review"):
                view = history[phase]
                got = reconcile(document["expected"], view["rows"])
                check(got == {"unit": view["status"]} == oracle(document["expected"], view["rows"]),
                      "observed effect")
    a, b = pairs["hidden_duplicate"]
    check(a["early"] == b["early"] == a["review"] == b["review"] and
          all(a["early"]["present"]) and a["early"]["status"] == "verified",
          "truncated history")
    check(pairs["echo_or_twice"][0]["early"]["status"] == "conflict", "duplicate report")
    print("Six pairs of identical first inputs with distinct truths checked.", flush=True)


def main():
    root = Path(__file__).resolve().parent
    files = {}
    for name, digest in FILES.items():
        path = root / name
        check(path.is_file() and not path.is_symlink(), "missing or linked file " + name)
        raw = path.read_bytes()
        check(hashlib.sha256(raw).hexdigest() == digest, "digest mismatch " + name)
        files[name] = raw.decode("utf-8")
    check(len(files) == 10, "version scope")
    sys.dont_write_bytecode = True
    from reconcile import reconcile
    import controls
    import example
    import test_reconcile

    suite = unittest.defaultTestLoader.loadTestsFromModule(test_reconcile)
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    check(result.wasSuccessful() and result.testsRun == 19 and not result.skipped, "unit tests")
    check(example.snapshots() == [
        {"a": "verified", "b": "unknown"}, {"a": "conflict", "b": "verified"}
    ], "read-only handoff")
    exhaust(reconcile)
    check_controls(files)
    check_pairs(files, reconcile)
    regenerated = controls.experiment()
    check(set(regenerated) == {"comparison.csv", "matrix.csv", "transitions.csv", "witnesses.json"},
          "control inventory")
    for name, body in regenerated.items():
        check(files[name] == body, "different generated evidence " + name)
    print("All evidence reproduced exactly.", flush=True)
    print("OK", flush=True)


if __name__ == "__main__":
    main()
