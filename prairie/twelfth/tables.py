"""Deterministic tables. Only --write creates files. Checks compare exact bytes."""
import csv
from io import StringIO
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def table(name, fields, rows, write=False):
    buf = StringIO()
    out = csv.writer(buf, lineterminator=chr(10))
    out.writerow(fields.split())
    count = 0
    for row in rows:
        assert len(row) == len(fields.split())
        out.writerow(row)
        count += 1
    p = ROOT / (name + ".csv")
    data = buf.getvalue().encode()
    if write:
        p.write_bytes(data)
    else:
        assert p.read_bytes() == data, name
    print(name, count, len(data), flush=True)


def read(name):
    with (ROOT / (name + ".csv")).open(newline="") as f:
        return list(csv.DictReader(f))


def launch(fn):
    if not __debug__ or sys.argv[1:] not in ([], ["--write"]):
        raise SystemExit("Use normal assertions, no options for a check or --write to generate.")
    fn(bool(sys.argv[1:]))
