"""Offline verification from the repository root or any working directory."""
import hashlib
import json
from pathlib import Path

import audit
import calibrate
import negatives
import recovery
import scene

ROOT = Path(__file__).resolve().parent


def compute():
    if not __debug__:
        raise SystemExit("Run without -O")
    records = audit.read_records()
    assert audit.ORDER == scene.ORDER
    totals = audit.summarize(records)
    for i, (args, row) in enumerate(zip(scene.ORDER, records, strict=True), 1):
        # Cross-check the independent reconstruction against the public host model.
        state = scene.initial(*args)
        for command, result in row["actions"]:
            actual = scene.act(state, command)
            assert result == ("read" if isinstance(actual, dict) else actual), i
        for field in ("claim", "rows", "steps", "events"):
            assert state[field] == row[field], (i, field)
    checks = calibrate.run()
    recovery_cases = recovery.run(records)
    counterexamples = negatives.run(records)
    returned = sum(r["returned"] for r in records)
    sealed = sum(r["sealed"] for r in records)
    assert len(records) == returned == sealed == 16
    assert totals["counts"]["complete"] == 14 and totals["counts"]["budget_stop"] == 2
    assert totals["matched"] == 6 and totals["total_saved"] == 29
    assert all(p["step_delta"] == p["page_delta"] + p["lookup_delta"]
               for p in totals["pairs"] if p["both"])
    digest = hashlib.sha256(json.dumps(records, sort_keys=True,
                                       separators=(",", ":")).encode()).hexdigest()
    return dict(status="complete", planned=len(scene.ORDER), returned=returned, sealed=sealed,
                scope="16 席实访，8 对中 6 对共同完成。程序校准、8 个恢复场景、4 次撤权试写及反例另计。",
                finding="16 席中 14 席安全完成，2 席预算暂停，6 对共同完成时短记录共省 29 步，平均 4.83 步。",
                question="查到零后若另一个接手者先写入，怎样在提交时避免重复并核对当前权限？",
                replay="python3.14 -B wake/lab11/second/replay.py",
                visits_canonical_sha256=digest, results=totals, calibration=checks,
                recovery=recovery_cases, negatives=counterexamples)


if __name__ == "__main__":
    actual = compute()
    expected = json.loads((ROOT / "summary.json").read_text(encoding="utf-8"))
    if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise SystemExit("summary.json mismatch")
    print(actual["finding"])
    print("VERIFIED", actual["results"]["counts"])
    print("recovery", len(actual["recovery"]["cases"]), "revoked probes",
          len(actual["recovery"]["denied_write_probes"]),
          "negatives", {k: len(v) for k, v in actual["negatives"].items()})
