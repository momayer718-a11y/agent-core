"""Project only anonymous station, activity and observed output to the learner."""

import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

from tables import dump, load


def build(development_data):
    view = [[r["panel"], r["word"], r["output"]] for r in load(development_data)]
    with TemporaryDirectory() as folder:
        for name in ("predict.py", "learning.py"):
            (Path(folder) / name).write_bytes(Path(name).read_bytes())
        proc = run([sys.executable, "-B", "-S", "-E", "learning.py"], cwd=folder,
                   input=json.dumps(view).encode("ascii"), capture_output=True, check=True)
    rules, schedule, evidence = json.loads(proc.stdout)
    frozen = json.dumps(rules, sort_keys=True, indent=2) + "\n"
    return {"rules.json": frozen.encode("ascii"), "training.csv": dump(schedule),
            "fit.csv": dump(evidence)}
