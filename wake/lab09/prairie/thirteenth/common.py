"""Shared text format and bit-set notation."""
from csv import writer
from io import StringIO
from pathlib import Path


def table(header, rows):
    buf = StringIO(newline="")
    out = writer(buf, lineterminator="\n")
    fields = header.split()
    out.writerow(fields)
    for row in rows:
        assert len(row) == len(fields)
        out.writerow(row)
    return buf.getvalue()


def new(files):
    for name, text in files.items():
        with Path(name).open("x", encoding="utf-8", newline="") as handle:
            handle.write(text)


def bits(mask):
    while mask:
        b = mask & -mask
        yield b.bit_length()-1
        mask ^= b


def listed(values):
    return ".".join(map(str, values))


def code(values):
    return "".join(map(str, values))


def graph(n, edges):
    near = [0]*n
    for i, j in edges:
        assert 0 <= i < n and 0 <= j < n and i != j
        near[i] |= 1 << j
        near[j] |= 1 << i
    return tuple(near)


def edges(near):
    return [(i, j) for i, row in enumerate(near) for j in bits(row) if i < j]
