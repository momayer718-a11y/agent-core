"""Read-only replay with only the standard library and the files of this stage."""

import ast
from csv import DictReader
from hashlib import sha256
import json
from math import comb, perm
from pathlib import Path
import re
import subprocess
import sys
import unittest
from xml.etree import ElementTree

sys.dont_write_bytecode = True
MANIFEST = "SHA256SUMS.txt"


def inventory():
    p = Path(MANIFEST)
    if p.is_symlink() or not p.is_file():
        raise ValueError("missing or unsafe manifest")
    checks = {}
    for row in p.read_text(encoding="utf-8").splitlines():
        digest, name = row.split("  ")
        if (name in checks or name == MANIFEST
                or not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9]+", name)):
            raise ValueError("invalid inventory")
        item = Path(name)
        if (not item.is_file() or item.is_symlink()
                or sha256(item.read_bytes()).hexdigest() != digest):
            raise ValueError("missing or changed: "+name)
        checks[name] = digest
    names = {f.name for f in Path(".").iterdir() if f.is_file() and not f.name.startswith(".")}
    if names != set(checks) | {MANIFEST} or len(checks) != 47:
        raise ValueError("unexpected files")
    return checks


def links():
    count = 0
    for p in Path(".").glob("*.md"):
        for name in re.findall(r"\]\(([^)]+)\)", p.read_text(encoding="utf-8")):
            assert Path(name).name == name and Path(name).is_file(), (p, name)
            count += 1
    for p in Path(".").glob("*.py"):
        ast.parse(p.read_text(encoding="utf-8"), feature_version=(3, 11))
    for p in Path(".").glob("*.svg"):
        root = ElementTree.parse(p).getroot()
        assert root.tag.endswith("}svg")
        for part in root.iter():
            assert part.tag.split("}")[-1] in {
                "svg", "title", "desc", "g", "rect", "text", "line", "path", "circle"}
            assert not any(k.endswith("href") or k.startswith("on") for k in part.attrib)
    return count


def coverage_totals():
    # Inclusion-exclusion for complete strings. For every non-initial gap,
    # the position must be missing and its preceding position must occur.
    checked = duplicate = complete = 0
    with Path("coverage.csv").open(encoding="utf-8", newline="") as stream:
        for row in DictReader(stream):
            a, b, k, trials, done, repeats, runs, missing = map(int, row.values())
            size = a+b
            first = int(a > 0)+int(b > 0)
            assert trials == size**k
            assert repeats == trials-perm(size, k)
            assert done == sum((-1)**j * comb(size, j)*(size-j)**k for j in range(size+1))
            assert missing == size*(size-1)**k
            assert runs == missing-(size-first)*(size-2)**k
            checked += trials
            duplicate += repeats
            complete += done
    assert (checked, duplicate, complete) == (20365, 13300, 363)


def test_receiver():
    def pipe(command, data):
        result = subprocess.run([sys.executable, *command], input=data,
                                capture_output=True, check=True, text=True)
        assert not result.stderr
        return result.stdout

    history = json.loads(Path("example.json").read_text(encoding="utf-8"))
    for inputs, wanted in [(("0??", "?11", "100"), ("check", [1, 2])),
                           (("1??", "?01", "010"), ("unresolved", []))]:
        for entry, readings in zip(history["history"], inputs, strict=True):
            entry[2] = readings
        frozen = pipe(["-B", "-S", "prepare.py"], json.dumps(history))
        assert set(json.loads(frozen)) == {"sources", "pairs", "requests", "tokens",
                                          "books", "available"}
        result = json.loads(pipe(["-B", "-I", "-S", "receiver.py"], frozen))
        assert [r["request"] for r in result] == history["requests"]
        assert (result[0]["state"], result[0]["read"]) == wanted



def rows(name):
    with Path(name).open(encoding="utf-8", newline="") as stream:
        return list(DictReader(stream))


def sums(data, keys):
    return tuple(sum(int(r[k]) for r in data) for k in keys.split())


def headlines(n):
    values = rows(f"scores{n}.csv")
    methods = ("current", "zero", "cuts", "singles", "joint", "oracle")
    totals = []
    for method in methods:
        by_method = [r for r in values if r["method"] == method]
        good, bad, abstained = sums([r for r in by_method if r["world"] == "stable"],
                                    "correct wrong unresolved")
        changed, = sums([r for r in by_method if r["world"] == "shift"], "wrong")
        totals.append((good, bad, abstained, changed))
    assert totals == {
        4: [(147456, 0, 442368, 0), (264960, 161280, 163584, 210432),
            (272868, 0, 316956, 105360), (321864, 0, 267960, 154050),
            (344796, 0, 245028, 163058), (516096, 0, 73728, 0)],
        5: [(594000, 0, 2376000, 0), (1967624, 653992, 348384, 1667928),
            (2140848, 0, 829152, 1277328), (2550672, 0, 419328, 1781540),
            (2582640, 0, 387360, 1797296), (2732400, 0, 237600, 0)],
    }[n]
    assert sums(rows(f"pairs{n}.csv"), "new_vs_singles fewer_vs_singles worse_vs_singles "
                "unresolved_live unresolved_no_copy") == {
        4: (22932, 19608, 0, 171300, 73728),
        5: (31968, 26376, 0, 149760, 237600),
    }[n]
    restore = rows(f"restore{n}.csv")
    fields = "histories trials online offline ambiguous local_cost unrestricted_cost improved"
    assert sums(restore, fields+" uses_outside") == {
        4: (13075, 117675, 74073, 7518, 36084, 61866, 61482, 348, 2338),
        5: (53112, 1274688, 1095888, 92232, 86568, 99480, 98760, 720, 10128),
    }[n]
    # Align each separate distance run with the original loss masks.
    for row in rows("distance.csv"):
        if int(row["n"]) != n:
            continue
        hidden = int(row["hidden"])
        m = sum(1 << (j*(n-1)+hidden) for j in range(n-1))
        old, = (r for r in restore if int(r["missing"]) == m)
        assert sums([old], fields) == sums([row], fields)


def extras():
    assert sums(rows("distance.csv"), "histories trials online offline ambiguous local_cost "
                "unrestricted_cost improved decoded") == (
                    3948, 93132, 80226, 5850, 7056, 9492, 8760, 732, 52704)
    family = rows("family.csv")
    assert sums(family, "trees subsets tree_subset_pairs") == (2044, 4088, 2796192)
    for k, r in zip(range(2, 11), family, strict=True):
        # Either the last cell or all earlier cells must be present.
        assert tuple(map(int, r.values())) == (
            k, 2**k, 2**(k+1), 2**(2*k+1), 1, 2**k+1, k, 1)
    loose = rows("relaxed.csv")
    assert len(loose) == 4
    answers = {(r["old01"], r["live_copy"]) for r in loose if r["late_A23"] == "1"}
    assert answers == {("100", "1"), ("110", "0")}


def main():
    if not __debug__:
        raise RuntimeError("keep assertions enabled for this audit")
    if Path.cwd() != Path(__file__).resolve().parent:
        raise ValueError("run inside the copied study folder")
    expected = inventory()
    print("Inventory", len(expected), "links", links(), flush=True)
    import audit_restore
    import audit_routes
    import check_ranges
    import contraction
    import figures
    import relax
    import restore
    import study
    import test_ranges

    generated = set()

    def compare(files):
        for name, data in files.items():
            if name in generated or Path(name).read_bytes() != data.encode("utf-8"):
                raise ValueError("reproduction mismatch: "+name)
            generated.add(name)

    tests = unittest.defaultTestLoader.loadTestsFromModule(test_ranges)
    outcome = unittest.TextTestRunner(verbosity=1).run(tests)
    if not outcome.wasSuccessful() or outcome.testsRun != 15 or outcome.skipped:
        raise RuntimeError("engineering tests incomplete")
    compare(check_ranges.outputs())
    coverage_totals()
    test_receiver()
    print("Coverage 20365, fresh reads 7, two handoff examples OK", flush=True)

    for n in (4, 5):
        compare(study.outputs(n))
        counts = audit_routes.run(n)
        assert counts == {4: (96, 13075, 499, 589824), 5: (3000, 53112, 3570, 2970000)}[n]
        print("Sites, histories, rules, trials per method", counts, flush=True)
        files, results = restore.outputs(n)
        compare(files)
        details = audit_restore.run(n, results)
        assert details == {4: (117675, 36084, (2, 3)), 5: (1274688, 86568, (2, 3))}[n]
        headlines(n)
        print("Delayed trials, ambiguous, bounds", details, flush=True)

    compare({"relaxed.csv": relax.result(), "coverage.svg": figures.drawing()})
    compare(contraction.outputs())
    extras()
    assert generated == {name for name in expected
                         if name.endswith((".json", ".csv", ".svg")) and name != "example.json"}
    assert expected == inventory()
    print("Distance 93132, subset comparisons 2796192, reproduced", len(generated), "files")
    print("PASS")


if __name__ == "__main__":
    main()
