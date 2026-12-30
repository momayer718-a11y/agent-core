"""Small ASCII evidence tables and isolated fitting."""

import csv
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def table(rows):
    rows = iter(rows)
    first = next(rows)
    output = io.StringIO()
    w = csv.DictWriter(output, list(first), lineterminator="\n")
    w.writeheader()
    w.writerow(first)
    w.writerows(rows)
    return output.getvalue().encode("ascii")


def read(data):
    return csv.DictReader(io.StringIO(data.decode("ascii")))


def training():
    import press

    old = table(press.old_records())
    profiles = {}
    with TemporaryDirectory() as empty:
        for kind in press.RETURNS:
            rows = []
            for row in read(old):
                if row.pop("site") == kind:
                    rows.append(row)
            result = subprocess.run([sys.executable, "-B", "-I", "-S", "-c", Path("learn.py").read_text()],
                                    cwd=empty, check=True, input=json.dumps(rows).encode("ascii"),
                                    stdout=subprocess.PIPE)
            profiles[kind] = json.loads(result.stdout)
    return {"old.csv": old, "frozen.json": (json.dumps(profiles, indent=2, sort_keys=True)
                                           + "\n").encode("ascii")}
