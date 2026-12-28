"""Cross-process replay. Each run creates and removes a private synthetic store."""

import json
import subprocess
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_core import Halt, Store, sha

from .relay import desk, live, paths


def handoff(action, root, ids):
    lib = live.library(Store(root))
    if action == "publish":
        return live.seed(lib)
    if action == "withdraw":
        lib.withdraw(ids["find"], "synthetic withdrawal")
        return {"withdrawn": "find"}
    wallet = {key: name for name, key in ids.items()}
    if action == "fallback":
        scene = paths.twins()[0]
        permit = live.Permit(
            "reader", sha(asdict(scene)), ids["alternative"], "schedule"
        )
        result = live.execute(
            lib,
            "replacement",
            "reader",
            scene,
            permit.root,
            "schedule",
            lambda _: permit,
        )
    elif action in ("red", "blue"):
        result = desk.consult(
            lib,
            ids["schedule"],
            dict(zip("ABCD", (1, 2, 3, 4), strict=True)),
            action,
            "reader",
        )
    else:
        raise ValueError("unknown operation")
    result["invocations"] = Counter(wallet[key] for key in result["invocations"])
    return result


def demo():
    with TemporaryDirectory() as root:

        def step(action, ids):
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "inheritance.demo",
                    "--child",
                    action,
                    root,
                ],
                input=json.dumps(ids),
                capture_output=True,
                text=True,
                check=True,
                cwd=Path(__file__).resolve().parents[1],
            )
            return json.loads(result.stdout)

        ids = step("publish", {})
        a = step("red", ids)
        b = step("blue", ids)
        replay = step("red", ids)
        step("withdraw", ids)
        denied = step("red", ids)
        fallback = step("fallback", ids)
        if (
            a != {**replay, "physical": a["physical"]}
            or replay["physical"] != 0
            or denied != {"blocked": "withdrawn capability"}
            or fallback["answer"] != a["answer"]
            or a["answer"] == b["answer"]
            or not a["invocations"].get("find")
        ):
            raise AssertionError("handoff failed")
        return {
            "red": a,
            "blue": b,
            "reopened_extra_observations": replay["physical"],
            "after_withdrawal": denied,
            "separately_reviewed_plan": fallback,
        }


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--child":
        try:
            data = handoff(sys.argv[2], sys.argv[3], json.load(sys.stdin))
        except Halt as e:
            data = {"blocked": str(e)}
    elif len(sys.argv) == 1:
        data = demo()
    else:
        raise SystemExit("run python3 -B -m inheritance.demo")
    print(json.dumps(data, sort_keys=True, indent=2))
