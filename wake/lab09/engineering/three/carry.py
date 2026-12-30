"""Exact number of distinguishable histories at the all-Y-delayed handoff."""

from contextlib import contextmanager
from csv import writer
from io import StringIO
from itertools import product
import json
import subprocess
import sys

import takeover

BITS = {"?": (0, 1), "0": (0,), "1": (1,)}


def full_images(f, n):
    images = {}
    lookup = format(f, "04b")[::-1]
    for x in product((0, 1), repeat=n):
        y = "".join(lookup[2*a+b] for a, b in zip(x, x[1:]))
        images[x] = 1 << int(y[::-1], 2)
    return images


def represent(bits, one_masks):
    return "".join("?" if bits & m and bits & ~m else "1" if bits & m else "0"
                   for m in one_masks)


def classes(f, n):
    truth = full_images(f, n)
    one = [sum(1 << y for y in range(2**(n-1)) if y & (1 << i)) for i in range(n-1)]
    images, margins = {}, {}
    witness = None
    count = 0
    for word in product("?01", repeat=n):
        name = "".join(word)
        bits = 0
        for x in product(*(BITS[v] for v in word)):
            bits |= truth[x]
        if bits != takeover.image(f, name):
            raise ValueError(("image mismatch", f, name))
        count += 1
        images.setdefault(bits, name)
        view = represent(bits, one)
        first = margins.setdefault(view, (name, bits))
        if witness is None and first[1] != bits:
            y = ((first[1] ^ bits) & -(first[1] ^ bits)).bit_length()-1
            witness = {"f": f, "n": n, "left": first[0], "right": name,
                       "summary": view, "reports": format(y, f"0{n-1}b")[::-1],
                       "left_possible": bool(first[1] & (1 << y)),
                       "right_possible": bool(bits & (1 << y))}
    book = tuple(sorted(images))
    if count != 3**n or book != takeover.dictionary(f, n):
        raise ValueError(("incomplete codebook", f, n))
    if witness is not None:
        witness["left_code"] = book.index(takeover.image(f, witness["left"]))
        witness["right_code"] = book.index(takeover.image(f, witness["right"]))
    complete = len(set(truth.values()))
    size = len(book)
    if f in (3, 5, 10, 12):
        assert complete == 2**(n-1) and size == 3**(n-1)
    if f in (6, 9):
        assert complete == 2**(n-1) and size == (3**n+1)//2-n
    return (f, n, count, complete, (complete-1).bit_length(), size,
            (size-1).bit_length(), len(margins)), book, witness


@contextmanager
def receiver():
    with subprocess.Popen([sys.executable, "-I", "-S", "-B", "takeover.py"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
        def send(packet):
            proc.stdin.write(json.dumps(packet, separators=(",", ":"))+"\n")
            proc.stdin.flush()
            return proc.stdout.readline().strip()
        try:
            yield send
        finally:
            proc.stdin.close()
            if proc.wait() != 0:
                raise ValueError("handoff receiver failed")


def play(send, f, n, book):
    """Each stream first gets an ID only, then at most one bit per exchange."""
    streams, words, reports = [], [], []
    for code, bits in enumerate(book):
        full = [format(k, f"0{n-1}b")[::-1] for k in range(1 << (n-1)) if bits & (1 << k)]
        for data in product("?01", repeat=n-1):
            facts = [(i+1, bit) for i, bit in enumerate(data) if bit != "?"]
            for seq in (facts, facts[::-1]):
                streams.append([f, n, code])
                words.append(full)
                reports.append(seq)
    total = len(streams)
    assert total == len(book)*2*3**(n-1)
    if send({"open": streams}) != "1"*total:
        raise ValueError("bad initial transfer")
    updates = last_rejects = 0
    for j in range(n-1):
        entries = []
        for k, seq in enumerate(reports):
            if j >= len(seq):
                continue
            pos, bit = seq[j]
            entries.append([k, pos, int(bit)])
            words[k] = [s for s in words[k] if s[pos-1] == bit]
        updates += len(entries)
        reply = send({"show": entries})
        expected = "".join("1" if group else "0" for group in words)
        if reply != expected:
            raise ValueError(("handoff prefix mismatch", f, n, j))
        last_rejects = reply.count("0")
    return (f, n, len(book), total, updates, total+updates, last_rejects)


def table(header, rows):
    buffer = StringIO()
    out = writer(buffer, lineterminator="\n")
    out.writerow(header.split())
    out.writerows(rows)
    return buffer.getvalue()


def outputs():
    results, transfers, differences = [], [], []
    with receiver() as send:
        for f in range(16):
            for n in range(2, 10):
                row, book, witness = classes(f, n)
                results.append(row)
                if witness is not None:
                    differences.append(witness)
                if n <= 5:
                    transfers.append(play(send, f, n, book))
    assert sum(r[2] for r in results) == 472320
    example = next((w for w in differences if w["f"] == 6), differences[0])
    packets = [{"open": [[example["f"], example["n"], example[k]]
                         for k in ("left_code", "right_code")]}]
    for pos, value in enumerate(example["reports"], 1):
        packets.append({"show": [[i, pos, int(value)] for i in (0, 1)]})
    with receiver() as send:
        demo = [send(op) for op in packets]
    assert demo[-1] in ("01", "10")
    return {
        "states.csv": table("f n prefixes complete bits_complete classes bits_classes marginal",
                            results),
        "transfer.csv": table("f n classes runs updates prefixes rejected", transfers),
        "collisions.json": json.dumps({"first": differences[0], "per_setting": differences,
                                       "demo": example, "replies": demo}, indent=2)+"\n",
        "example.txt": "".join(json.dumps(p, separators=(",", ":"))+"\n" for p in packets),
    }


if __name__ == "__main__":
    for title, data in outputs().items():
        print(title, len(data))
