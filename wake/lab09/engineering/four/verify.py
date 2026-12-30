"""Read-only replay with only the standard library and the files of this stage."""

import ast
from csv import DictReader
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import os
import sys
import unittest
from xml.etree import ElementTree

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError("keep assertions enabled for this audit")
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
    if names != set(checks) | {MANIFEST} or len(checks) != 67:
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


def rows(name):
    with Path(name).open(encoding="utf-8", newline="") as f:
        return list(DictReader(f))


def sums(data, columns):
    return tuple(sum(int(row[key]) for row in data) for key in columns.split())


def check_engineering():
    import test_chronicle

    result = unittest.TestResult()
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_chronicle)
    suite.run(result)
    if not result.wasSuccessful() or result.testsRun != 16 or result.skipped:
        raise RuntimeError((result.failures, result.errors, result.skipped))
    v = rows("chronicle.csv")
    assert len(v) == 15
    assert sums(v, "trials valid inversion barrier by_tick inclusive prefix_only") == (
        333453, 66495, 202392, 64566, 18108, 32586, 167322)
    assert len(json.loads(Path("reopens.json").read_bytes())["reopens"]["reads"]) == 10
    print("Chronicle: 16 tests, 333453 cases, 10 fresh reopens", flush=True)


def research(stage):
    raw = rows(stage+"_scores.csv")
    conditions = rows("conditional.csv")
    for machine in ("queue", "cool"):
        def group(view, method="local", twins=False):
            return [r for r in raw if r["view"] == view and r["machine"] == machine
                    and r["method"] == method and r["gate"].startswith("twin") == twins]

        dense = group("dense")
        sparse = group("sparse")
        expected = {
            ("dev", "queue"): (11808, 5760, 1152, 204, 7044, 384, 308, 13710, 1704, 12120,
                               404, 652, 1152, 1380),
            ("dev", "cool"): (7920, 4032, 296, 0, 1310, 96, 76, 4538, 382, 8834,
                              0, 0, 300, 300),
            ("test", "queue"): (12816, 6336, 1314, 102, 6930, 518, 420, 13886, 2772, 15660,
                                320, 584, 1314, 1602),
            ("test", "cool"): (11232, 5760, 336, 52, 864, 148, 114, 5950, 452, 13372,
                               0, 0, 348, 420),
        }[stage, machine]
        dirty, targets, hit, zero, lead, free, still, cost, saved, missed, four, bad, true, retro = expected
        assert sums(dense, "runs dirty target hit wrong ever_wrong retracted") == (
            5760, 4284 if machine == "queue" else 3924, 2016, 0, 0, 0, 0)
        assert sums(sparse, "runs dirty target hit wrong zero lead by_U both_free matched2") == (
            23040, dirty, targets, hit, 0, zero, lead, 0, free, hit)
        assert sums(group("sparse", twins=True), "runs target hit wrong") == (9216, 0, 0, hit)
        assert sums(group("sparse", "known"), "hit") == (true,)
        assert sums(group("sparse", "backfill"), "hit") == (retro,)
        assert sums(group("dense", "four"), "hit ever_wrong") == (four, bad)
        assert sums(group("sparse", "open"), "ever_pick") == (0,)
        for panel in (dense, sparse):
            assert sums(panel, "queries cost saved missed") == (138240, cost, saved, missed)
        sub = [r for r in conditions if r["stage"] == stage and r["machine"] == machine]
        assert sums(sub, "hit both_free both_still relative_free") == (hit, free, still, 0)
        print(stage, machine, "dense 0, sparse", hit, "of", targets,
              "single-line errors, wrong on twins", hit, flush=True)


def schedules():
    import check_density

    assert check_density.run() == 279
    for order, machine, peak in [("dev", "queue", 7), ("dev", "cool", 12),
                                 ("test", "queue", 6), ("test", "cool", 9)]:
        def table(filename):
            return [r for r in rows(filename) if (r["stage"], r["machine"]) == (order, machine)]
        d = table("density.csv")
        q = table("phases.csv")
        assert [int(r["k"]) for r in d] == list(range(25))
        overall = [Fraction(int(r["hit"]), int(r["subsets"])) for r in d]
        conditional = [Fraction(int(r["hit"]), int(r["dirty"])) for r in d[1:]]
        assert overall.index(max(overall)) == peak and overall[peak] > overall[1]
        assert overall[0] == overall[24] == 0
        assert conditional == sorted(conditional, reverse=True)
        assert Fraction(*sums(q, "hit subsets")) != overall[6]
        assert sum(int(r["subsets"]) for r in d) == 2304*(1 << 24)
    print("Schedules: 279 patterns, four full 24-round counts, phase and DP checks", flush=True)


def controlled():
    import check_pulse

    check_pulse.run()
    table = rows("pulse_scores.csv")
    assert sums(table, "runs before5_changes later loss dense_hit relative_free") == (
        86016, 0, 0, 0, 0, 0)
    for stage, machine, old, new, earlier, costs in [
            ("dev", "queue", 228, 228, 64, (2936, 3000)),
            ("dev", "cool", 56, 60, 26, (902, 1038)),
            ("test", "queue", 294, 294, 0, (3426, 3426)),
            ("test", "cool", 90, 102, 20, (1420, 1500))]:
        for mask in ("0", "8", "15"):
            batch = [r for r in table if r["stage"] == stage and r["machine"] == machine
                     and r["mask"] == mask]
            a = [r for r in batch if r["gate"] in ("A", "B")]
            b = [r for r in batch if r["gate"].startswith("twin")]
            assert sums(batch, "runs") == (1344,)
            assert sums(a, "runs hit wrong earlier cost") == (
                384, old if mask == "0" else new, 0, 0 if mask == "0" else earlier,
                costs[int(mask != "0")])
            assert sums(b, "runs hit wrong") == (384, 0, old if mask == "0" else new)
    minima = rows("pulse_minima.csv")
    assert len(minima) == 110 and all("8" in r["min_equal"].split(".") for r in minima)
    print("Single batch: 86016 paired conditions, clocks, controls, decisions and costs", flush=True)


def main():
    os.chdir(Path(__file__).resolve().parent)
    checked = inventory()
    references = links()
    print("Inventory:", len(checked), "digests and", references, "links", flush=True)
    generated = set()

    def same(data):
        for name, content in data.items():
            assert name in checked and name not in generated
            if content.encode("utf-8") != Path(name).read_bytes():
                raise ValueError("replay disagrees: "+name)
            generated.add(name)

    import check_chronicle
    same(check_chronicle.outputs())
    check_engineering()
    import audit
    import experiment
    for stage in ("dev", "test"):
        same(experiment.outputs(stage))
        audit.run(stage)
        research(stage)
    import density
    same(density.outputs())
    schedules()
    import pulse
    same(pulse.outputs())
    controlled()
    import explain
    import figures
    same(explain.outputs())
    same(figures.outputs())
    assert generated == {f for f in checked if Path(f).suffix in (".json", ".csv", ".svg")}
    assert inventory() == checked
    print("PASS", len(generated), "data and figure files regenerated in memory, no writes")


if __name__ == "__main__":
    main()
