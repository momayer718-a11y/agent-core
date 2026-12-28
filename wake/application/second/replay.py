"""Offline replay from new ledgers, not a recount of the published decisions."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import calibrate
from e1_lab import HERE, require
from inspect_worlds import verify
from run import encode, measure
from score import load, score


def same(actual, expected, label):
    if actual != expected:
        raise ValueError("evidence differs: " + label)


def serialized(document):
    return (json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


def check_archive():
    for name, expected in (
        ("PLAN.md", "63fea34f03a168caeddfea05884998d64d0eb549755df013c459474d24fd0108"),
        ("review.py", "648218a6a2d0d2dd42ce245872b3983628785dd66d82e5a43a6fdd5d60b738f6"),
        ("dev-first.jsonl", "66517c91f9c865026b8860359d9c43e8c92f9b62b95d65a1c39191412d05077e"),
    ):
        same(hashlib.sha256((HERE / name).read_bytes()).hexdigest(), expected, name)
    original = load("dev-first")
    same([t.count("?") for row in original for t in row["traces"] if "?" in t],
         [24, 24, 24], "initial open traces")
    for row in original:
        row["traces"] = [t.replace("?", "") for t in row["traces"]]
    same(encode(original), encode(load("dev")), "observer revision")


def validate_rows(group, rows, expected):
    score({group: rows})  # requires an exact one-to-one match with the plan
    same(encode(rows).encode(), expected, group)


def summarize(calibration, groups):
    trusted = score({g: groups[g] for g in ("dev", "hold")})
    by_group = {g: score({g: batch}) for g, batch in groups.items()}
    for phase in "PAF":
        require(trusted["phases"][phase]["mismatch"] == 0, "trusted outcome changed")
    require(by_group["edge"]["phases"]["F"]["confusion"] == {"SR": 2, "UR": 2},
            "missing counterexample")
    require(trusted["lag"]["immediate"] == trusted["lag"]["events"] == 18, "lag changed")
    return dict(
        status="complete", planned=0, returned=0, sealed=0,
        sample="application-v2", baseline="4a10a7ff7d44ae5772ca08238b4a4e509e9ccb3a",
        registration="464610acbcea3cfacc793dca076f7baacc057b4f",
        scope="无访客。60 个程序场景，开发 32、留出 24、边界 4。强退校准 1 次另列。重跑和读点不重复计样本。",
        program_scenarios=60, calibration=calibration, groups=by_group, trusted=trusted,
        finding="可信条件内终态误放 0/44、误停 0/12、未决 8/56，旧视图或可伪造的查询记录导致边界误放 4/4。",
        question="在使用时如何确认视图仍新鲜，且效果查询不受自报者控制？",
        disposition="仅限受信单机合成计词的人工参考，禁止据此自动执行或重试。",
        limitations=["预先公开组合，路径隔离修订时已见留出", "冻结快照和离散读点，未验证原子撤权",
                     "本机产物和模拟权限，无法证明外部效果或真实授权"],
        replay='python3.14 -B "$(find . -type f -path \'*/application/second/replay.py\' -print -quit)"',
        rejected_inputs=["missing", "duplicate", "changed_decision", "hidden_failure"],
    )


def negatives(groups, summary):
    batch = groups["hold"]
    expected = (HERE / "hold.jsonl").read_bytes()
    changed = deepcopy(batch)
    changed[0]["states"] = "RRR" if changed[0]["states"] != "RRR" else "SSS"
    bad = deepcopy(summary)
    bad["groups"]["edge"]["phases"]["F"]["false_allow"] = 0
    checks = {
        "missing": lambda: validate_rows("hold", batch[:-1], expected),
        "duplicate": lambda: validate_rows("hold", batch[:-1] + batch[:1], expected),
        "changed_decision": lambda: validate_rows("hold", changed, expected),
        "hidden_failure": lambda: same(serialized(bad), serialized(summary), "summary"),
    }
    same(list(checks), summary["rejected_inputs"], "negative controls")
    for label, check in checks.items():
        try:
            check()
        except ValueError:
            continue
        raise RuntimeError("accepted " + label)


def rebuild():
    check_archive()
    calibration = calibrate.measure()
    groups = {}
    for group in ("dev", "hold", "edge"):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            rows = measure(base, group)
            verify(base, rows)
            validate_rows(group, rows, (HERE / (group + ".jsonl")).read_bytes())
            groups[group] = rows
    summary = summarize(calibration, groups)
    negatives(groups, summary)
    return summary


if __name__ == "__main__":
    result = rebuild()
    same((HERE / "summary.json").read_bytes(), serialized(result), "summary")
    print(result["finding"])
    print("OK: 1 calibration, 60 scenes, 300 reads, 4 rejected inputs; no execution grant")
