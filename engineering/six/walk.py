"""Read one published example through the offline timeline and cohort checks."""

import argparse
import json
from pathlib import Path

from bridges import combine
from fixture import play

# The local bridges module first selects the adjacent product checkout.
# isort: split
from corework.contrast import contrast
from corework.contrastscope import compare_scope, declare

HERE = Path(__file__).resolve().parent
TITLES = {
    "stay": "乙一直按时",
    "gone": "乙持续晚到",
    "temporary": "乙只晚一次",
    "twice": "乙持续晚到，甲又早到",
}
STOP = 300


def work(pairs):
    # All pre-submission time here is required preparation. Project the original
    # rows as if completion, local receipt and external receipt coincided.
    result = {"A": [], "B": []}
    for i, pair in enumerate(pairs, 1):
        for side, (arrival, setup, sent, start, done) in zip(result, pair, strict=True):
            assert sent == arrival + setup and start >= sent and done == start + 4
            result[side].append((f"{side}{i}", arrival, 0, sent, done, done, None))
    return result


def scope():
    # No observed results go into the declaration.
    order = {s: [f"{s}{i}" for i in range(1, 17)] for s in "AB"}
    return {
        "order": order,
        "primary": ["A"],
        "limits": {"A": 8, "B": 8},
        "required": ["service", "rest", "priority"],
        "conditions": {
            arm: {
                name: {k: [v, 0] for ids in order.values() for k in ids}
                for name, v in (("service", 4), ("rest", 10), ("priority", 1))
            }
            for arm in ("left", "right")
        },
    }


def replay():
    reference = json.loads((HERE / "fixture_hold.json").read_bytes())["examples"][
        "arrival"
    ]
    design = (
        reference["block"],
        reference["period"],
        reference["early"],
        reference["shorter"],
        reference["target"] - 1,
        reference["settling"],
    )
    assert design == (4, 17, 1, 0, 8, 10)
    spec = scope()
    mark = declare(spec)["scope_id"]
    observed, cases, report = {}, {}, {}
    for label, title in TITLES.items():
        shift = {"temporary": "once", "twice": "gone"}.get(label, label)
        later = int(label == "twice")
        held, real = (play(design, shift, mode, later) for mode in ("held", "real"))
        assert real[8:11] == reference["trace"][label]
        observed[label] = work(real)
        cases[label] = combine([work(held), observed[label]])
        checked = compare_scope(cases[label], spec, STOP, expect=mark, focus="A10")
        assert checked["state"] == "matched" and not checked["execution_authorized"]
        sides = checked["view"]["sides"]
        for side, entry in sides.items():
            assert entry["action"]["state"] == "same"
            for arm, pairs in (("left", held), ("right", real)):
                jobs = entry["costs"][arm]["jobs"]
                assert len(jobs) == 16
                for i, row in enumerate(pairs, 1):
                    a, setup, s, _, d = row["AB".index(side)]
                    assert jobs[f"{side}{i}"] == [0, setup, d - s, 0, d - a]
        costs = checked["summary"]["by_side"]
        report[label] = {
            "title": title,
            "ready": real[8][0][-1] + design[-1],
            "rows": real[8:11],
            "held": held[8:11],
            "next": [row[-1] - row[0] for row in real[9]],
            "total_change": [costs[s]["change"][0] for s in "AB"],
            "slower": checked["summary"]["all"]["slower"],
        }
    assert [r["total_change"] for r in report.values()] == [
        [0, 0],
        [-28, 0],
        [4, 4],
        [-24, 0],
    ]
    # Different B calendars: compare local histories, never price them as a matched pair.
    twins = combine([observed["gone"], observed["temporary"]])
    early = contrast(twins, 171, focus="A10")
    assert early["focus"]["decision"]["local"] is True
    complete = contrast(twins, STOP)
    assert complete["sides"]["A"]["local"]["id"] == "A11"
    assert complete["sides"]["A"]["action"]["state"] == "same"
    assert complete["sides"]["B"]["local"]["id"] == "B10"
    rejected = compare_scope(twins, spec, STOP, expect=mark)
    assert rejected["state"] == "different" and rejected["summary"] is None
    return cases, spec, report


def main():
    if not __debug__:
        raise SystemExit("Use Python with assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--json", action="store_true", help="show four checked traces")
    options.add_argument("--case", choices=TITLES, help="export a core contrast input")
    options.add_argument(
        "--scope", action="store_true", help="export the common declaration"
    )
    args = parser.parse_args()
    cases, spec, report = replay()
    if args.json or args.case or args.scope:
        data = report if args.json else cases[args.case] if args.case else spec
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    print("第九件由第 153 拍提前到第 152 拍。甲照旧准备四拍，156 递交。")
    for row in report.values():
        done = row["rows"][0][0][-1]
        a, prep = row["rows"][1][0][:2]
        x, y = row["next"]
        u, v = row["total_change"]
        print(
            f"{row['title']}　{done} 完成，{row['ready']} 可用。"
            f"下件 {a} 到，准备 {prep} 拍，甲乙各用 {x}、{y} 拍。"
            f"同一日程下比一直准备，全程变化 {u:+d}、{v:+d} 拍。"
        )
    print("乙持续晚到与只晚一次，甲到第十件决定时经历相同，第十一件才看出差别。")
    print("两边主动等待始终为零。乙的到货不同，拒绝把这两张日程当成同一批来合计。")


if __name__ == "__main__":
    main()
