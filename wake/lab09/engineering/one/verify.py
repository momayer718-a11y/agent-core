"""Offline read-only replay. Run from the directory containing the study."""

import ast
import re
import sys
import unittest
from collections import Counter
from csv import DictReader
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree

sys.dont_write_bytecode = True
MANIFEST = "SHA256SUMS.txt"


def inventory():
    source = Path(MANIFEST)
    if source.is_symlink() or not source.is_file():
        raise ValueError("missing or unsafe manifest")
    signed = {}
    for line in source.read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ")
        if (not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9]+", name)
                or name in signed or name == MANIFEST):
            raise ValueError("invalid inventory")
        p = Path(name)
        if not p.is_file() or p.is_symlink() or sha256(p.read_bytes()).hexdigest() != digest:
            raise ValueError("missing or changed: "+name)
        signed[name] = digest
    actual = {p.name for p in Path(".").iterdir() if p.is_file() and not p.name.startswith(".")}
    if len(signed) != 23 or actual != set(signed) | {MANIFEST}:
        raise ValueError("unexpected inventory")
    return signed


def links():
    count = 0
    for page in Path(".").glob("*.md"):
        for link in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
            assert Path(link).name == link and Path(link).is_file(), (page, link)
            count += 1
    for p in Path(".").glob("*.py"):
        ast.parse(p.read_text(encoding="utf-8"), feature_version=(3, 11))
    graphic = ElementTree.parse("recovery.svg").getroot()
    assert graphic.tag.endswith("}svg")
    for node in graphic.iter():
        assert node.tag.split("}")[-1] in {
            "svg", "g", "title", "desc", "rect", "line", "circle", "text"}
        assert not any(k.endswith("href") or k.startswith("on") for k in node.attrib)
    return count


def exact_counts():
    # Six out-of-scope symbols. Each additional in-scope epoch contributes
    # two symbols, one for each flag. Inclusion-exclusion counts mixed flags.
    seen = set()
    with Path("decisions.csv").open(encoding="utf-8", newline="") as stream:
        for row in DictReader(stream):
            k, e = int(row["length"]), int(row["request"])
            assert (k, e) not in seen
            seen.add((k, e))
            base = 6+2*min(e-1, 3)
            upto = 6+2*min(e, 3)
            one_flag = (base+1)**k-base**k if e <= 3 else 0
            expected = {
                "no_grant": 6**k, "future_epoch": base**k-6**k,
                "stale_epoch": 12**k-upto**k, "granted": one_flag, "revoked": one_flag,
                "conflict": upto**k-base**k-2*one_flag, "checks": 12**k,
            }
            assert all(int(row[key]) == value for key, value in expected.items()), row
    assert seen == {(k, e) for k in range(5) for e in range(1, 6)}


def routing_totals():
    fields = ("unique graphs local_miss unsolved zero positive worlds impossible_worlds "
              "drop_failed majority_final count_holds_final prefixes enough_prefixes "
              "majority_prefix count_holds_prefix").split()
    table = [line.split("|")[2:4] for line in Path("ROUTING.md").read_text(
        encoding="utf-8").splitlines() if line.startswith("|")][2:]
    totals = {"class": Counter(), "label": Counter()}
    with Path("counts.csv").open(encoding="utf-8", newline="") as stream:
        for row in DictReader(stream):
            dest = totals[row.pop("unit")]
            if row["q"] == "2":
                dest["unique"] += int(row["graphs"])
            dest.update({k: int(v) for k, v in row.items()})
    for name, pair in zip(fields, table, strict=True):
        assert [totals[unit][name] for unit in ("class", "label")] == [
            int(x.replace(",", "")) for x in pair], name


def main():
    if not __debug__:
        raise RuntimeError("keep assertions enabled for the audit")
    if Path.cwd() != Path(__file__).resolve().parent:
        raise RuntimeError("run in the study directory")
    signed = inventory()
    print("Checked", len(signed), "digests and", links(), "links", flush=True)

    import audit
    import crosscheck
    import figures
    import survey
    import test_authority

    suite = unittest.defaultTestLoader.loadTestsFromModule(test_authority)
    if suite.countTestCases() != 14 or not unittest.TextTestRunner().run(suite).wasSuccessful():
        raise RuntimeError("unit tests failed")
    results = crosscheck.outputs()
    exact_counts()
    print("Compared 113105 decisions and checked all outcome totals", flush=True)
    results.update(survey.outputs())
    results["recovery.svg"] = figures.drawing()
    assert set(results) == {name for name in signed if name.endswith((".csv", ".svg"))}
    for name, data in results.items():
        if data.encode("utf-8") != Path(name).read_bytes():
            raise ValueError("replay differs: "+name)
    routing_totals()
    print("Reproduced nine tables, their summary and the figure", flush=True)
    sizes = audit.run()
    assert sizes == (28143, 194374, 1173240, 2080)
    print("Independent check of policies, scenarios, read sets and stress cases", sizes)
    assert inventory() == signed
    print("PASS")


if __name__ == "__main__":
    main()
