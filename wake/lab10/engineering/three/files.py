"""Shared in-memory table encoding and isolated training call."""

import csv
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def table(records):
    stream = io.StringIO()
    records = iter(records)
    header = next(records)
    writer = csv.DictWriter(stream, list(header), lineterminator="\n")
    writer.writeheader()
    writer.writerow(header)
    writer.writerows(records)
    return stream.getvalue().encode("ascii")


def read(data):
    yield from csv.DictReader(io.StringIO(data.decode("ascii")))


def training():
    from plant import old_records

    data = table(old_records())
    with TemporaryDirectory() as folder:
        child = subprocess.run([sys.executable, "-B", "-I", "-S", "-c", Path("learn.py").read_text()],
                               cwd=folder, input=json.dumps(list(read(data))).encode("ascii"),
                               stdout=subprocess.PIPE, check=True)
    fitted = json.loads(child.stdout)
    for field in ("colors", "intervals"):
        if fitted["loop"][field] != fitted["bath"][field]:
            raise ValueError("different baselines must be scored separately")
    return {"old.csv": data,
            "frozen.json": (json.dumps(fitted, indent=2, sort_keys=True) + "\n").encode("ascii")}
