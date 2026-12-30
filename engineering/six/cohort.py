"""Replay declared scope checks from published E1 and E3 records. No new jobs."""

import argparse
import csv
import json
import subprocess
import sys
from collections import Counter
from hashlib import sha256
from io import StringIO
from pathlib import Path

from bridges import combine, convert

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
from corework.contrastscope import compare_scope, declare


def e1_cases(folder):
    import match

    records, _ = match.load(folder)
    stats = Counter()
    for i in range(576):
        old = None
        for shifted in (False, True):
            packet = match.packet(records, i, (i - 36) % 576 if shifted else i)
            a, b = packet["base"], packet["trial"]
            case = combine(convert({**a, "events": a["events"] + b["events"]}))
            scope = {
                "order": case["order"],
                "primary": ["A"],
                "limits": {"A": 2, "B": 2},
                "required": packet["required"],
                "conditions": {"left": a["conditions"], "right": b["conditions"]},
            }
            ans = compare_scope(case, scope, 129)
            if not shifted:
                old = ans["timeline"]
                assert ans["state"] == "matched"
                stats["matched"] += 1
                del scope["conditions"]["left"]["order"]
                missing = compare_scope(case, scope, 129)
                assert missing["state"] == "unknown" and missing["summary"] is None
                stats["absent"] += 1
            else:
                agree = records[i]["case"][3] == records[(i - 36) % 576]["case"][3]
                assert ans["state"] == ("matched" if agree else "different")
                stats["offset_compatible" if agree else "offset_rejected"] += 1
                if not agree:
                    assert ans["view"] is ans["summary"] is None
                    stats["same_evidence"] += int(old == ans["timeline"])
    assert stats == dict(
        matched=576,
        absent=576,
        offset_compatible=72,
        offset_rejected=504,
        same_evidence=96,
    )
    return stats


def e3_case(row):
    streams = []
    for mode in "KL":
        jobs = {side: [] for side in "ABCDE"}
        codes = bytes.fromhex(row[mode])
        assert len(codes) == 18
        for i in range(6, 18):
            n = i % 3
            base = 16 * i + 4
            offsets = [
                -int(i == int(row["h"])),
                int(row["b"][n]) * 3,
                1 + int(row["c"][n]),
                2 + int(row["d"][n]),
                3 + int(row["e"][n]),
            ]
            items = [(codes[i] >> j) & 3 for j in (6, 4, 2, 0)]
            values = [items[0], 0] + items[1:]
            for side, offset, v in zip("ABCDE", offsets, values, strict=True):
                arrive = base + offset
                wait, q = divmod(v, 2)
                span = (
                    1 + (items[0] & 1)
                    if side == "B"
                    else 2 + wait + q * (2 if side == "A" else 1)
                )
                finish = arrive + span
                jobs[side].append(
                    (side + str(i), arrive, wait, arrive + wait, finish, finish, None)
                )
        streams.append(jobs)
    case = combine(streams)
    spec = {
        "order": case["order"],
        "primary": ["A", "B"],
        "limits": dict(zip("ABCDE", (3, 1, 3, 3, 3), strict=True)),
        "required": ["stages"],
        "conditions": {
            arm: {
                "stages": {
                    k: [1 if side == "B" else 2, 0]
                    for side, ids in case["order"].items()
                    for k in ids
                }
            }
            for arm in ("left", "right")
        },
    }
    return case, spec


def read_e3(folder, inventory):
    record = json.loads(inventory.read_bytes())["lines"]["E3"]
    for z in range(8):
        key = f"hold_cases_{z:03b}.csv"
        if folder is None:
            body = subprocess.check_output(
                [
                    "git",
                    "-C",
                    ROOT,
                    "show",
                    record["head"] + ":" + record["folder"] + "/" + key,
                ]
            )
        else:
            body = (folder / key).read_bytes()
        assert sha256(body).hexdigest() == record["files"][key]
        yield from csv.DictReader(StringIO(body.decode()))


def e3_cases(folder, inventory):
    stats = Counter()
    aggregate = Counter()
    for row in read_e3(folder, inventory):
        stats["source"] += 1
        if row["valid"] != "1":
            continue
        stats["selected"] += 1
        case, spec = e3_case(row)
        pin = declare(spec)["scope_id"]
        full = compare_scope(case, spec, 400, expect=pin)
        assert full["state"] == "matched" and not full["execution_authorized"]
        out = full["summary"]
        for side, score in out["by_side"].items():
            assert score["change"] == [
                int(row[side + "_" + f]) for f in ("total", "worst", "late")
            ]
            for key in ("slower", "faster"):
                assert len(score[key]) == int(row[side + "_" + key])
            aggregate[side] += score["change"][0]
        assert out["primary"]["change"] < 0 and not out["primary"]["slower"]
        assert out["all"]["change"] == int(row["net"])
        stats["others_harmed"] += bool(out["others"]["harmed"])
        stats["others_slower"] += bool(out["others"]["slower"])
        stats["overall_worse"] += out["all"]["change"] > 0
        stats["overall_flat"] += out["all"]["change"] == 0
        stats["overall_better"] += out["all"]["change"] < 0
        missing = {
            "order": {s: v for s, v in case["order"].items() if s != "E"},
            "events": [v for v in case["events"] if v["id"][0] != "E"],
        }
        incomplete = compare_scope(missing, spec, 400, expect=pin)
        assert incomplete["missing_sides"] == ["E"] and incomplete["summary"] is None
        stats["omitted_blocked"] += 1
        entries = case["events"]
        last = next(
            r
            for r in entries
            if r["id"] == "E17" and r["arm"] == "right" and r["kind"] == "known"
        )
        entries.remove(last)
        entries.append({**last, "seen": 400})
        late = compare_scope(case, spec, 400, expect=pin)
        assert late["state"] == "incomplete" and late["summary"] is None
        stats["late_blocked"] += 1
    assert stats["source"] == 34560 and stats["selected"] == 2592
    assert stats["others_harmed"] == 2198 and stats["overall_worse"] == 232
    assert aggregate["A"] == -14472 and not aggregate["B"]
    return {"summary": stats, "time_change": aggregate}


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--e1", type=Path)
    parser.add_argument("--e3", type=Path)
    parser.add_argument("--inventory", type=Path, default=HERE / "inventory.json")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.root / "engineering/five"))
    result = {
        "previous": e1_cases(args.e1),
        "five_parties": e3_cases(args.e3, args.inventory),
    }
    if args.check:
        assert result == json.loads((HERE / "cohort.json").read_bytes())
        print("Cohorts, rejections, target jobs and downstream costs agree.")
    else:
        print(json.dumps(result, indent=2, sort_keys=True))
