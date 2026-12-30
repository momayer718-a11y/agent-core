"""Lossless dictionary for repeated receipt strings. No files are written here."""

import csv
from io import StringIO
import re

from survey import csv_bytes


def is_trace(name):
    return re.fullmatch(r"[xyz]_[01]+\.csv", name) is not None


def read(data):
    return csv.reader(StringIO(data.decode("ascii")))


def compact(raw):
    lookup = {}
    new = {}

    def token(field):
        if len(field) < 30 or not re.fullmatch("[0-9a-f]+", field):
            return field
        if field not in lookup:
            lookup[field] = "T"+str(len(lookup))
        return lookup[field]

    for name in sorted(raw):
        if is_trace(name):
            new[name] = csv_bytes([[token(v) for v in row] for row in read(raw[name])])
        else:
            new[name] = raw[name]
    records = [[key, value] for value, key in lookup.items()]
    for pos in range(0, len(records), 12000):
        new["words_%03d.csv" % (pos//12000)] = csv_bytes(
            [["token", "sequence"], *records[pos:pos+12000]])
    return new


def expand(published):
    lookup = {}
    for name in sorted(published):
        if name.startswith("words_"):
            rows = read(published[name])
            if next(rows) != ["token", "sequence"]:
                raise ValueError("word header")
            for key, value in rows:
                if key != "T"+str(len(lookup)):
                    raise ValueError("word order")
                lookup[key] = value
    raw = {}
    for name, data in published.items():
        if name.startswith("words_"):
            continue
        if is_trace(name):
            raw[name] = csv_bytes([[lookup.get(v, v) for v in row] for row in read(data)])
        else:
            raw[name] = data
    return raw
