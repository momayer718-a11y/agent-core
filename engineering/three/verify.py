"""Verify this release from a main checkout. No network access or branch checkouts."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def read(name):
    return json.loads((HERE / name).read_bytes())


def run(args, folder=HERE):
    env = dict(
        os.environ,
        PYTHONPATH=str(ROOT),
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    env.pop("PYTHONOPTIMIZE", None)
    label = " ".join([str(folder.relative_to(ROOT)), *args])
    print("Checking", label, flush=True)
    outcome = subprocess.run(
        [sys.executable, "-B", *args],
        cwd=folder,
        env=env,
        capture_output=True,
        timeout=1800,
        check=False,
    )
    if outcome.returncode:
        sys.stderr.buffer.write(outcome.stdout)
        sys.stderr.buffer.write(outcome.stderr)
        raise SystemExit(f"failed {label}")
    return outcome.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--full",
        action="store_true",
        help="include source, CLI, simulation and history checks",
    )
    opts = parser.parse_args()
    if not __debug__ or not (ROOT / "corework/watchbook.py").is_file():
        raise SystemExit("Use a main checkout with assertions enabled")
    if opts.full:
        run(["check.py"])
    demo = run(["-m", "corework", "warning-demo"], ROOT).decode()
    assert "[west] 暂缓" in demo and "[east] 仍可参考" in demo
    assert json.loads(run(["intake.py"])) == read("intake.json")
    run(["review.py"])
    run(["test_drift.py"])
    assert json.loads(run(["example.py", "--json"]))["first"] == {
        "visible": 27,
        "spare": 25,
    }
    summary = json.loads(run(["drift.py", "--demo"]))
    assert summary["execution_authorized"] is False and len(summary["review"]) == 2
    print("Short checks passed. Synthetic inputs only.", flush=True)
    if not opts.full:
        return
    run(["-m", "unittest", "discover", "-s", "tests", "-t", ".", "-q"], ROOT)
    run(["-m", "unittest", "test_agent_core", "-q"], ROOT)
    run(["study.py", "check"])
    assert json.loads(run(["control.py"])) == read("pilot.json")
    run(["transfer.py", "check"])
    audit = json.loads(run(["probe.py"]))
    assert audit["press_cases"] == 84 and audit["store_bound"] == {
        "states": 118,
        "edges": 1293,
        "first_short_edges": 267,
    }
    run(["verify.py"], HERE / "silence")
    run(["verify.py"], HERE / "rewire")
    run(["trial.py", "check"])
    run(["countercheck.py"])
    run(["pilot.py", "--check"])
    print("Full verification passed. All comparisons use pinned or regenerated inputs.")


if __name__ == "__main__":
    main()
