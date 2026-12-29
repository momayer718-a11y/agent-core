"""Small deterministic UTF-8 tables. Producers only create absent files."""
from csv import writer
from io import StringIO
from pathlib import Path


def table(columns, rows):
    out = StringIO(newline="")
    w = writer(out, lineterminator="\n")
    names = columns.split()
    w.writerow(names)
    for row in rows:
        assert len(row) == len(names)
        w.writerow(row)
    return out.getvalue()


def save_new(files):
    for name, text in files.items():
        with Path(name).open("x", encoding="utf-8", newline="") as f:
            f.write(text)
