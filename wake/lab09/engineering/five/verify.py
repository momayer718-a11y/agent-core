"""Read-only replay with only the standard library and the files of this stage."""

import ast
from csv import DictReader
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
    if names != set(checks) | {MANIFEST} or len(checks) != 76:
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


def lookup(table, keys):
    records = rows(table+".csv")
    index = {tuple(r[k] for k in keys.split()): r for r in records}
    assert len(index) == len(records)
    return index


def checks(row, fields, values):
    assert tuple(int(row[name]) for name in fields.split()) == values, (row, fields, values)


def engineering():
    import test_twostream

    suite = unittest.defaultTestLoader.loadTestsFromModule(test_twostream)
    result = unittest.TestResult()
    suite.run(result)
    if not result.wasSuccessful() or result.testsRun != 16 or result.skipped:
        raise RuntimeError((result.failures, result.errors, result.skipped))
    data = rows("receipts.csv")
    assert len(data) == 20
    assert sums(data, "cases valid order duplicate inclusive completion global_id suffix") == (
        279620, 16148, 144576, 118896, 5296, 2836, 15664, 191808)
    sample = json.loads(Path("reopens.json").read_bytes())["example"]
    assert len(sample["reads"]) == 14
    for arm, expected in [("base", (6, 6)), ("trial", (4, 9))]:
        times = sample["reads"][9]["result"][arm]
        assert set(times) == set(sample["jobs"])
        totals = {a: 0 for a in "ab"}
        for job, (owner, arrived, demand, _) in sample["jobs"].items():
            s, t, u = times[job]
            assert arrived <= s <= t < u and u-t == demand
            totals[owner] += u-arrived
        assert (totals["a"], totals["b"]) == expected
    print("Module: 16 tests, 279620 finite cases, 14 reopened streams", flush=True)


def primary(stage):
    data = lookup(stage+"_scores", "machine method")
    forks = lookup(stage+"_forks", "machine")
    tests = lookup(stage+"_audit", "rig")
    a = stage == "dev"
    n = 512 if a else 6272
    predicted = {
        "latch": (416, 256, 32, 5504) if a else (5460, 3072, 404, 74416),
        "instant": (416, 416, 0, 5952) if a else (5460, 5460, 0, 80280),
        "hot": (0, 0, 448, -2432) if a else (0, 0, 5864, -32344),
        "free": (0, 0, 0, 0), "serial": (0, 0, 0, 0),
        "reset": (192, 128, 192, 1408) if a else (3588, 1944, 1592, 24384)}
    assert len(data) == 90 and len(forks) == len(tests) == 6
    for machine, values in predicted.items():
        checks(data[machine, "local"], "runs joint joint_no_slower harmed net transfer",
               (n, *values, 0))
        checks(tests[machine,], "runs policy_calls mirror_checks", (n, 16*n, n))
        for method in ("erased", "direct", "fixed", "wait"):
            assert data[machine, method]["joint"] == "0"
    for row in data.values():
        assert int(row["service"]) == int(row["runs"])*32
        assert int(row["totalA"])+int(row["totalB"]) == sum(
            int(row[key]) for key in ("service", "outside", "queue"))
    checks(forks["latch",], "no_turn patches patch_changed patch_lost gain_now gain_later",
           (64, 448, 448, 128, 256, 160) if a else (408, 5864, 5864, 1500, 3072, 2388))
    checks(forks["hot",], "patches patch_gained", (704, 672) if a else (8936, 8532))
    checks(data["latch", "same"], "joint net_only", (0, 256) if a else (1076, 1996))
    checks(data["latch", "stale"], "joint", (288,) if a else (3834,))
    shifted = [int(data["latch", "shift"+str(i)]["joint"]) for i in range(1, 7)]
    assert shifted == ([384, 352, 448, 352, 384, 448] if a else
                       [5204, 4980, 4788, 4772, 5124, 5864])
    assert sum(shifted) < 6*predicted["latch"][0] < 6*shifted[-1]
    examples = json.loads(Path(stage+"_examples.json").read_bytes())["latch"]
    for item in examples.values():
        evidence = item["audit_cut"]
        assert [c["complete"] for c in evidence["cuts"]] == [False, False, True]
        assert [c["joint"] for c in evidence["cuts"]][:2] == [None, None]
        assert [c["missing_trial"] for c in evidence["cuts"]] == [["B7"], ["B7"], []]
    print(stage, "six devices", n, "per device, joint and item checks passed", flush=True)


def cuts():
    import check_cut

    check_cut.run()
    results = lookup("cut_scores", "stage scope branch")
    missing = lookup("ambiguity", "stage")
    hist = rows("keys.csv")
    for stage in ("dev", "test"):
        dev = stage == "dev"
        expected = (136, 448, 40, 256, 128, 0) if dev else (573, 5864, 229, 5068, 1858, 0)
        checks(missing[stage,], "keys moves mixed_keys mixed_cases min_wrong_now min_lost_joint",
               expected)
        for branch in ("stay", "stay_clear", "flip"):
            checks(results[stage, "tail", branch], "runs joint different new_turn",
                   (448, 416, 0, 0) if dev else (5568, 5312, 0, 0))
        for branch, expected in (("home", (4224, 4908)), ("home_clear", (3456, 4908))):
            checks(results[stage, "all", branch], "joint different", (288, 384) if dev else expected)
        keys = [{k: int(v) for k, v in r.items() if k not in ("stage", "past")}
                for r in hist if r["stage"] == stage]
        assert not any(r["joint_only_direct"] for r in keys)
        keep = sum(r["direct_now"] if r["joint_only_turn"] else min(r["turn_now"], r["direct_now"])
                   for r in keys)
        lost = sum(r["joint_only_turn"] for r in keys if r["turn_now"] < r["direct_now"])
        assert (keep, lost) == ((160, 32) if dev else (2286, 472))
    print("Cut: all position swaps, memory resets and conflicting local keys checked", flush=True)


def rank_trial(stage):
    import check_rank

    check_rank.run(stage)
    table = lookup("rank_"+stage+"_scores", "regime priority method")
    more = lookup("rank_"+stage+"_forks", "regime priority")
    dev = stage == "dev"
    group = 2048 if dev else 8192
    rank = (0, 128, 448, 448, 448, 0) if dev else (0, 2688, 3200, 3200, 3200, 2304)
    double = (0, 576, 1024, 0, 0, 704) if dev else (0, 3968, 5376, 0, 0, 3712)
    for i, regime in enumerate(("h0", "h1", "h2", "h3", "h4", "wave")):
        checks(table[regime, "changing", "rank"], "runs joint", (group, rank[i]))
        checks(table[regime, "changing", "double"], "joint", (double[i],))
        checks(table[regime, "fixed", "rank"], "joint", (0,))
        if regime != "wave":
            checks(table[regime, "fixed", "rank"], "turns", (0,))
        for priority in ("fixed", "changing"):
            for method in ("wait", "erased"):
                checks(table[regime, priority, method], "joint", (0,))
    checks(more["wave", "fixed"], "double_turn simultaneous split",
           (640, 320, 0) if dev else (2560, 1280, 0))
    print(stage, "rank: all", 12*group, "cases and controls checked", flush=True)


def main():
    os.chdir(Path(__file__).resolve().parent)
    files = inventory()
    print("Inventory:", len(files), "digests and", links(), "links", flush=True)
    generated = set()

    def same(payload):
        for name, value in payload.items():
            assert name in files and name not in generated
            if value.encode("utf-8") != Path(name).read_bytes():
                raise ValueError("replay mismatch: "+name)
            generated.add(name)

    import check_twostream
    same(check_twostream.outputs())
    engineering()
    import arena
    import audit
    import inspect_run
    for stage in ("dev", "test"):
        same(arena.outputs(stage))
        same(inspect_run.outputs(stage))
        same(audit.run(stage))
        primary(stage)
    import law
    import cut
    same(law.outputs())
    same(cut.outputs())
    cuts()
    import ranked
    for stage in ("dev", "test"):
        same(ranked.outputs(stage))
        rank_trial(stage)
    import figures
    same(figures.outputs())
    assert generated == {f for f in files if Path(f).suffix in (".csv", ".json", ".svg")}
    assert inventory() == files
    print("PASS", len(generated), "files rebuilt in memory, input files unchanged")


if __name__ == "__main__":
    main()
