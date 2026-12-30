"""Read-only verification for the standalone catalog and synthetic study."""

import ast
import csv
import hashlib
from pathlib import Path
import re
import sys
import unittest
from xml.etree import ElementTree

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent


def manifest():
    sums = {}
    for line in (ROOT / "SHA256.txt").read_text(encoding="utf-8").splitlines():
        key, name = line.split("  ")
        assert re.fullmatch(r"[A-Za-z0-9_]+[.](md|csv|svg|py)", name)
        assert name not in sums
        target = ROOT / name
        assert target.is_file() and not target.is_symlink()
        content = target.read_bytes()
        assert len(content) < 4000000 and hashlib.sha256(content).hexdigest() == key, name
        sums[name] = key
    files = {f.name for f in ROOT.iterdir() if f.suffix in {".py", ".csv", ".md", ".svg"}}
    assert set(sums) == files and len(files) == 38
    for name in sums:
        if name.endswith(".md"):
            doc = (ROOT / name).read_text(encoding="utf-8")
            for link in re.findall(r"\]\(([^)]+)\)", doc):
                assert link in sums or link == "SHA256.txt", (name, link)
        elif name.endswith(".py"):
            ast.parse((ROOT / name).read_text(encoding="utf-8"), feature_version=(3, 11))
    return sums


def catalog_checks():
    import catalog_check
    import test_catalog
    tests = unittest.defaultTestLoader.loadTestsFromModule(test_catalog)
    result = unittest.TestResult()
    tests.run(result)
    if not result.wasSuccessful() or result.skipped or result.testsRun != 15:
        raise ValueError(result.failures, result.errors, result.skipped)
    exact = catalog_check.exhaustive()
    assert exact.encode() == (ROOT / "catalog_counts.csv").read_bytes()
    values = {r["metric"]: int(r["count"]) for r in csv.DictReader(exact.splitlines())}
    assert values["queries"] == 524288 and values["snapshots"] == 262144
    assert values["suggestions"] == 12687 and values["usable_3"] == 25
    assert values["immediate_extra"] == 8571 and values["same_name_extra"] == 192
    print("Catalog passed: 15 tests and 524288 independent closure comparisons", flush=True)


def generated():
    import cold
    import warm
    import history
    import quotient
    import chart
    names = {"catalog_counts.csv"}
    for module in (cold, warm, history, quotient):
        for label, content in zip(module.FILES, module.records(), strict=True):
            name = label + ".csv"
            assert name not in names and (ROOT / name).read_bytes() == content.encode(), name
            names.add(name)
    assert names == {f.name for f in ROOT.glob("*.csv")} and len(names) == 17
    size = 0
    for name in names:
        with (ROOT / name).open(encoding="utf-8", newline="") as stream:
            table = csv.reader(stream)
            header = next(table)
            assert len(header) == len(set(header))
            for row in table:
                assert len(row) == len(header) and all(row)
                size += 1
    assert size == 64883
    svg = chart.figure()
    assert svg.encode() == (ROOT / "loop.svg").read_bytes()
    for element in ElementTree.fromstring(svg).iter():
        assert element.tag.split("}")[-1] in {"svg", "title", "desc", "path", "text", "rect"}
    print("Reproduced 17 tables, 64883 data rows and one figure", flush=True)


def totals():
    def read(name):
        with (ROOT / (name + ".csv")).open(encoding="utf-8") as stream:
            return list(csv.DictReader(stream))
    def counts(rows, *fields):
        return tuple(sum(int(r[k]) for r in rows) for k in fields)
    assert [counts([z], "correct_yes", "false_yes", "false_no", "correct_no")
            for z in read("cold_scores")] == [(67, 446, 0, 2727), (67, 13, 0, 3160), (67, 13, 0, 3160)]
    by_time = {(z["scope"], z["type"], int(z["idle"])): z for z in read("quiet")}
    for group, n, failures in [("across", 21398, [11123, 5026, 1678, 260, 130]),
                               ("within", 10141, [7320, 4011, 1803, 401, 186])]:
        for tick in range(37):
            r = by_time[group, "all", tick]
            assert int(r["pairs"]) == n and int(r["frozen_unsafe"]) == failures[0]
            assert int(r["unsafe"]) == (failures[tick] if tick < 5 else 0)
    assert counts(read("reset"), "nonempty", "different") == (6518, 6518)
    xs = read("suffix")
    for test, expected in {"stock": (2013900, 1224232), "last1": (528533, 255068),
                           "last2": (144945, 52932), "last3": (38575, 10260),
                           "sum3": (239777, 127350)}.items():
        assert counts([r for r in xs if r["test"] == test], "pairs", "unsafe") == expected
    for test, expected in [("last3", (13392, 0)), ("sum3", (85320, 30240))]:
        tall = [r for r in xs if r["test"] == test and r["type"] == "min2"]
        assert counts(tall, "pairs", "unsafe") == expected
    for has_one, expected in [(True, (109572, 12046)), (False, (32768, 0))]:
        records = [r for r in read("formula") if ("1" in r["layout"]) == has_one]
        assert counts(records, "transitions", "errors") == expected


def main():
    if not __debug__:
        raise RuntimeError("verify with assertions enabled")
    before = manifest()
    catalog_checks()
    import independent
    independent.check()
    generated()
    totals()
    assert manifest() == before
    print("PASS")


if __name__ == "__main__":
    main()
