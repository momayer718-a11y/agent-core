"""Read-only verification from a copy of this directory, using the standard library."""

import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import audit
import test_presentation

HOST = """
import json
from presentation import render
projection = json.load(sys.stdin)
try:
    print(render(projection["rows"], projection["summary"]), end="")
except ValueError:
    print("REJECTED", end="")
"""


def fresh(program: str, value: dict) -> str:
    program = "import sys\nsys.path.insert(0, '.')\n" + program
    reply = subprocess.run(
        [sys.executable, "-I", "-B", "-S", "-X", "utf8", "-c", program],
        cwd=ROOT, input=json.dumps(value).encode(), capture_output=True, timeout=60,
    )
    if reply.returncode != 0 or reply.stderr:
        raise RuntimeError(reply.stderr.decode("utf-8", errors="replace"))
    return reply.stdout.decode("utf-8")


def host_checks() -> None:
    cases = json.loads(Path("acceptance.json").read_text(encoding="utf-8"))
    screens = []
    for i, case in enumerate(cases, 1):
        projection = {k: case[k] for k in ("rows", "summary")}
        text = fresh(HOST, projection)
        audit.inspect_screen(projection["rows"], projection["summary"], text)
        screens.append(f"第{i}轮 · {case['label']}\n\n" + text)
    audit.require(("\n\n".join(screens) + "\n").encode() == Path("acceptance.txt").read_bytes(),
                  "cross-process output mismatch")
    mixed = {"rows": cases[-1]["rows"], "summary": cases[-2]["summary"]}
    audit.require(fresh(HOST, mixed) == "REJECTED", "mixed snapshots accepted")
    sample = fresh('import runpy\nrunpy.run_path("example.py", run_name="__main__")', {})
    audit.require("下一步  [proof]" in sample and "禁止重试" in sample, "small example")
    print("Seven fresh processes matched. Mixed snapshot rejected. Example OK.", flush=True)


def main() -> None:
    os.chdir(ROOT)
    source = ast.parse(Path("presentation.py").read_text(encoding="utf-8"))
    audit.require(not any(isinstance(node, ast.Assert) for node in ast.walk(source)),
                  "runtime validation must work without assertions")
    result = unittest.TestResult()
    unittest.defaultTestLoader.loadTestsFromModule(test_presentation).run(result)
    audit.require(result.testsRun > 0 and result.wasSuccessful() and not result.skipped,
                  (result.failures, result.errors, result.skipped))
    print(result.testsRun, "unit tests passed", flush=True)
    host_checks()
    measured = audit.run()
    expected = Path("audit.json").read_bytes()
    audit.require((json.dumps(measured, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
                  == expected, "independent replay mismatch")
    counts = measured["total"]
    print(counts["valid"], "valid projections,", counts["swaps"], "bad swaps rejected")
    print("OK")


if __name__ == "__main__":
    main()
