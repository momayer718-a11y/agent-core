"""Standalone reconstruction. Run with Python 3.14 and assertions enabled."""
import json
from pathlib import Path
import sys
import tempfile

import ambiguity
import boundary
import interface_test
from calibrate import calibration
from dynamics import PANELS
from measure import aggregate
from run import HERE, batch, frozen, sha
from verify_counts import same, validate_rows, verify_counts, verify_partitions


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def load(name):
    return json.loads((HERE / (name+".json")).read_bytes(), object_pairs_hook=unique)


def validate_archive(raw, rebuilt, codes):
    rows = [json.loads(line, object_pairs_hook=unique) for line in raw.splitlines()]
    validate_rows(rows, codes)
    if raw != rebuilt:
        raise ValueError("archive changed")
    return rows


def mutations(original):
    lines = original.splitlines(keepends=True)
    errors = []
    for test in ("missing", "duplicate", "reordered", "changed-output", "changed-damage",
                 "invented-probe", "changed-decision", "unexpected-label", "duplicate-key", "truncated"):
        altered = lines.copy()
        row = json.loads(lines[0])
        if test == "missing":
            del altered[0]
        elif test == "duplicate":
            altered[1] = altered[0]
        elif test == "reordered":
            altered[:2] = reversed(altered[:2])
        elif test == "duplicate-key":
            altered[0] = b'{"mechanism":"R",' + altered[0][1:]
        elif test == "truncated":
            altered[0] = b"{\n"
        else:
            if test == "changed-output":
                row["answers"]["base"][0] = 0
            if test == "changed-damage":
                row["host"]["actions"][0]["removed"] = []
            if test == "invented-probe":
                row["host"]["probes"]["off"] = [1]
            if test == "changed-decision":
                row["observer"]["path"] = False
            if test == "unexpected-label":
                row["answer_key"] = 0
            altered[0] = json.dumps(row, sort_keys=True, separators=(",", ":")).encode()+b"\n"
        try:
            validate_archive(b"".join(altered), original, "RPUD")
        except (ValueError, AssertionError):
            errors.append(test)
    assert len(errors) == 10
    return errors


def rebuild():
    if not __debug__:
        raise SystemExit("Enable assertions")
    pins = {"PLAN.md": "157cda39a3ebd91f1466f628ec27c59d12edf2f9e412c86923e1d1730c8d12cf",
            "freeze.json": "1d3b4c76fe57603ddc076a6384651917fa34abeca67091cff3d578a652331299",
            "BOUNDARY.md": "0a6cd3442e9aac192b1a39c030475936d01586d6dd9533018faff2ebfa2364c1"}
    for file, digest in pins.items():
        same(sha((HERE / file).read_bytes()), digest, file)
    same(frozen(), load("freeze"), "frozen implementations")
    rows, sizes = [], []
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        room = root / "empty"
        room.mkdir()
        same(calibration(room), load("calibration"), "calibration")
        for i, codes in enumerate(("RPUD", "SGF", "LHN", "XCJ"), 1):
            dest = root / f"batch{i}"
            regenerated = batch(i, dest)
            raw = (HERE / f"batch{i}.jsonl").read_bytes()
            group = validate_archive(raw, (dest / "rows.jsonl").read_bytes(), codes)
            same(load(f"batch{i}"), regenerated, "batch statistics")
            verify_counts(group, regenerated)
            sizes.append(len(group))
            rows.extend(group)
            if i == 1:
                rejected = mutations(raw)
        assert sizes == [1024, 768, 768, 768]
        stats = aggregate(rows)
        verify_counts(rows, stats)
        ambiguity_data = ambiguity.analyze(rows)
        same(ambiguity_data, load("ambiguity"), "indistinguishability")
        levels = ambiguity_data["by_visible_panels"]
        verify_partitions(rows, levels, PANELS)
        pressure = boundary.test(rows, room)
        same(pressure, load("boundary"), "selector probes")
        reads, replies, api = interface_test.exercise(rows, room)
        same(api, load("interface"), "observer probes")
        same(reads, (HERE / "examples.jsonl").read_text(), "examples")
        same(replies, (HERE / "expected.jsonl").read_text(), "example outputs")
    data = stats.pop("mechanisms")
    summary = dict(**stats, batch_sizes=sizes, programs=len(data), cuts=3*len(rows),
                   paired_answers=3*len(rows)*len(PANELS), paired_conditions=len(PANELS),
                   budget={k: sum(x["budget"][k] for x in data.values())
                           for k in ("initial", "writes", "toggles", "used", "probes")},
                   min_errors={n: {k: v["min_errors"] for k, v in group.items()}
                               for n, group in levels.items()},
                   pair_matches=ambiguity_data["pair_matches"], selector_test=pressure["counts"],
                   rejected_records=rejected, rejected_anonymous=len(api["rejected"]))
    summary["by_program"] = {
        code: dict(perfect={k: c["all_three"] for k, c in d["panels"].items()},
                   blank_hits=d["panels"]["blank"]["hits"],
                   best={k: c["best"] for k, c in d["capacity"].items()})
        for code, d in data.items()}
    return summary


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--records"]):
        raise SystemExit("Expected no arguments or --records")
    result = rebuild()
    if sys.argv[1:]:
        print(json.dumps(result, indent=2))
        raise SystemExit(0)
    s = load("summary")
    same(s["results"], result, "summary results")
    same([s[k] for k in ("planned", "returned", "sealed")], [0, 0, 0], "visitor totals")
    same(s["program_scenarios"], {"main": 3328, "calibration": 52, "selector_pairs": 256}, "scope")
    assert s["status"] == "complete" and all(s[k] for k in ("scope", "finding", "question", "replay"))
    print("PASS 3328 trajectories | 9984 main cuts | 169728 paired answers | 2 observer passes")
    print("PASS 256 selector pairs | 10 rejected records | 10 rejected anonymous inputs")
    print(json.dumps(result["relay_tests"], sort_keys=True))
