"""Fit one device per isolated interpreter without device metadata."""

import csv
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def records():
    with (ROOT / "old.csv").open(encoding="utf-8") as f:
        old = list(csv.DictReader(f))
    models = {}
    summary = [("device", "depth", "prefixes", "classes", "missing_arcs", "conflicting_arcs",
                "replay_errors", "first_prefix", "second_prefix", "action", "chosen")]
    for device in sorted({r["device"] for r in old}):
        lines = [r["tape"] for r in old if r["device"] == device]
        proc = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "fit.py")],
                              input=json.dumps(lines), capture_output=True, text=True, check=True)
        graph, depth, audit = json.loads(proc.stdout)
        models[device] = graph
        summary.extend((device, *row, int(row[0] == depth)) for row in audit)
    return {"frozen.json": json.dumps(models, sort_keys=True, separators=(",", ":")) + "\n",
            "fits.csv": "".join(",".join(map(str, row))+"\n" for row in summary)}


if __name__ == "__main__":
    for filename, data in records().items():
        with (ROOT / filename).open("x", encoding="utf-8") as f:
            f.write(data)
