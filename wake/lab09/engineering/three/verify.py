"""Read-only replay with only the standard library and the files of this stage."""

import ast
from csv import DictReader
from hashlib import sha256
import json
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
    if names != set(checks) | {MANIFEST} or len(checks) != 51:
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


def projection():
    counts = rows("projection.csv")
    assert len(counts) == 16
    for row in counts:
        n, t, trials, empty, one, two, conflict, *_ = map(int, row.values())
        visible = (0, 4, 12, 20)[t]
        assert trials == 20**n == empty+one+two+conflict
        assert empty == (20-visible)**n
    assert sums(counts, "trials empty one two conflict event inclusive last_arrival") == (
        33684, 13376, 8948, 7792, 3568, 10760, 15132, 6456)
    data = json.loads(Path("boundary.json").read_text(encoding="utf-8"))
    checks = data["fresh"]["reads"]
    assert len(checks) == 8
    assert [r["cutoff"] for r in checks if r["result"] == "conflict"] == [6, 8]


def claims(stage):
    scores = rows(f"{stage}_scores.csv")
    pairs = rows(f"{stage}_pairs.csv")
    expected = {
        "dev": {"tank": (352, 562, 126, 444, 1204, 544, 3240, 2226, 534, 0, 0),
                "wheel": (672, 400, 116, 396, 1104, 1256, 2892, 1812, 452, 0, 84)},
        "test": {"tank": (416, 684, 106, 310, 1172, 688, 2640, 1864, 392, 0, 0),
                 "wheel": (672, 568, 104, 276, 1068, 1040, 2380, 1640, 332, 0, 84),
                 "window": (288, 872, 104, 298, 1126, 1146, 2424, 2250, 380, 132, 20)},
    }[stage]
    for device, target in expected.items():
        def take(name):
            return [r for r in scores if r["device"] == device and r["method"] == name]

        for name in ("keep", "feedback", "rank", "latest", "row", "partial", "joint", "backfill"):
            records = take(name)
            assert len(records) == 32
            assert sums(records, "runs unanswered pending") == (2688, 0, 0)
            for r in records:
                c = lambda key: int(r[key])
                assert c("correct")+c("wrong") == 12*c("runs")
                assert c("held") == c("saved")+c("cost")
                assert c("correct") == c("retained")+c("cost")
                assert c("wrong") == c("left")+c("saved")
                assert c("bad_runs") == sum(c(k) for k in ("early", "spot", "after", "never"))
                assert c("runs") == c("clean")+c("bad_runs")
                assert 12*c("held") == c("matched_saved")+c("matched_cost")
        main = take("joint")
        matched = [r for r in pairs if r["device"] == device]
        reported = sums(main, "clean early spot after never cost left matched_first")
        delta = sums(matched, "fake_early partial_over_full joint_over_partial")
        assert reported+delta == target
        assert 12*reported[1] > reported[-1]
        assert sums(take("backfill"), "early")[0] == reported[1]+delta[0]
        assert reported[-2] > sums(take("feedback"), "left")[0]
        assert not any(int(r["held"]) for r in main if r["mode"] in ("clean", "hidden"))
        assert sums(take("keep"), "held") == (0,)
        assert sums(take("feedback"), "early spot") == (0, 0)
    examples = json.loads(Path(f"{stage}_examples.json").read_text(encoding="utf-8"))
    if stage == "dev":
        assert examples["wheel"]["backfill_only"]["run"] == 228
        assert examples["wheel"]["early_no_complete_witness"]["run"] == 735
    else:
        assert examples["window"]["joint_over_partial"]["run"] == 763
        assert examples["window"]["partial_over_full"]["run"] == 616


def clocks():
    assert sums(rows("widths.csv"), "observations inconsistent compatible minimal") == (
        354240, 226444, 127796, 800)
    timing = rows("times.csv")
    assert sums(timing, "observations") == (1416960,)
    for name, expected in {"immediate": (0, 0, 0), "edge": (226444, 226444, 1),
                           "reverse": (221782, 2790492, 24), "weave": (178876, 737456, 5)}.items():
        data = [r for r in timing if r["clock"] == name]
        advance = max(int(r["max_advance"]) for r in data)
        assert sums(data, "backdated earlier_ticks")+(advance,) == expected
        assert sums(data, "observations inconsistent") == (354240, 226444)


def main():
    if not __debug__:
        raise RuntimeError("keep assertions enabled for this audit")
    if Path.cwd() != Path(__file__).resolve().parent:
        raise ValueError("run in the copied study directory")
    checks = inventory()
    print("Manifest", len(checks), "links", links(), flush=True)

    import audit
    import audit_carry
    import audit_obstruction
    import carry
    import check_asof
    import figures
    import obstruction
    import test_asof
    import trial

    generated = set()

    def compare(files):
        for name, data in files.items():
            if name in generated or Path(name).read_bytes() != data.encode("utf-8"):
                raise ValueError("reproduction mismatch: "+name)
            generated.add(name)

    suite = unittest.defaultTestLoader.loadTestsFromModule(test_asof)
    result = unittest.TextTestRunner().run(suite)
    if not result.wasSuccessful() or result.testsRun != 16 or result.skipped:
        raise RuntimeError("incomplete engineering tests")
    compare(check_asof.outputs())
    projection()
    print("Projection 33684, fresh reads 8", flush=True)
    for stage, wanted in (("dev", (2, 5376, 608, 76)), ("test", (3, 8064, 912, 114))):
        compare(trial.conduct(stage))
        counts = audit.run(stage)
        assert counts == wanted
        claims(stage)
        print(stage, "devices, runs, streams, logged phases", counts, flush=True)
    compare(obstruction.outputs())
    assert audit_obstruction.run() == (64, 800)
    clocks()
    print("Observations 354240, clocks 1416960, minimal witnesses 800", flush=True)
    compare(carry.outputs())
    counts = audit_carry.run()
    assert counts == (472320, (1696, 205104, 528752, 733856, 117552), 70)
    print("Handoff inputs, transfer totals, settings with collisions", counts, flush=True)
    compare({"arrival.svg": figures.drawing()})
    assert generated == {name for name in checks if name.endswith((".csv", ".json", ".svg", ".txt"))}
    assert checks == inventory()
    print("PASS", len(generated), "artifacts reproduced byte for byte")


if __name__ == "__main__":
    main()
