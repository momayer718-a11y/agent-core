"""Synthetic stock use and offline interventions. Never imported by the observer."""

import csv
import io
from itertools import product

BATCHES = "01234567"
MIXED = "123456"
DEVICES = ("switch", "pair")
NAMES = (("A", "Z"), ("T", "C"))


def words(alphabets):
    return ("".join(p) for p in product(*alphabets))


def colours(w):
    return f"{int(w):03b}"


def reverse(s):
    return "".join(str(int(colours(w)[::-1], 2)) for w in s)


def lines(s, sync):
    return s, s if sync else reverse(s)


def charges(device, stream):
    """One integer per batch. The reserve supply keeps the machine working."""
    if device not in DEVICES:
        raise ValueError(device)
    previous = None
    room = 0
    tape = []
    for w in stream:
        used = 0
        for colour in colours(w):
            if previous != colour or (device == "pair" and room == 0):
                used += 1
                room = 2
            previous = colour
            if device == "pair":
                room -= 1
        tape.append(used)
    return tuple(tape)


def delivery(s, route, architecture, disabled=()):
    """Re-run only the physical dependency in copies with lines removed."""
    actual = lines(s, architecture == "sync")
    if architecture in ("single", "sync"):
        return "" if route in disabled else actual[route]
    if architecture == "gate":
        return "" if disabled else actual[route]
    if architecture == "bypass":
        # The master order feeds an independent downstream copy.
        return (s, reverse(s))[route]
    if architecture == "spare":
        # A sorter restores the manifest from either copy of the same contents.
        return (s, reverse(s))[route] if len(disabled) < 2 else ""
    raise ValueError(architecture)


def impact(device, s, route, architecture):
    original = charges(device, delivery(s, route, architecture))
    result = ""
    for disabled in ((0,), (1,), (0, 1)):
        replica = charges(device, delivery(s, route, architecture, disabled))
        result += str(int(replica != original))
    return result


def label_tape(tape, stock):
    labels = ""
    for taken in tape:
        stock -= taken
        labels += "R" if stock < 0 else "N"
    return labels


def first_error(s, tape, stock, rule):
    actual = label_tape(tape, stock)
    return next((t for t, (q, v) in enumerate(zip(s, actual, strict=True), 1)
                 if rule["old"][q] != v), 0)


def digits(tape):
    return "".join(map(str, tape))


def csv_text(header, rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header.split())
    writer.writerows(rows)
    return out.getvalue()


def old_runs():
    for device in DEVICES:
        for s in words([BATCHES]*3):
            use = charges(device, delivery(s, 0, "sync"))
            yield device, s, digits(use), label_tape(use, 12)
