"""Independent checks by erasing complete words and projecting visible reports."""

from collections import Counter
from csv import DictReader
from itertools import product
import json
from pathlib import Path
import subprocess
import sys


def read(name):
    with Path(name+".csv").open(encoding="utf-8", newline="") as stream:
        return {(int(d["f"]), int(d["n"])): tuple(map(int, list(d.values())[2:]))
                for d in DictReader(stream)}


def family(f):
    if f in (0, 15):
        return 0
    if f in (1, 7, 8, 14):
        return 1
    if f in (2, 4, 11, 13):
        return 2
    if f in (3, 5, 10, 12):
        return 3
    return 6


def word_image(f, xs):
    return tuple((f >> ((a << 1) | b)) % 2 for a, b in zip(xs, xs[1:]))


def classes(f, n):
    # Propagate full outputs to all observations of their generating inputs.
    by_x = {}
    full = set()
    for xs in product((0, 1), repeat=n):
        output = word_image(f, xs)
        full.add(output)
        for prefix in product(*[(v, None) for v in xs]):
            by_x.setdefault(prefix, set()).add(output)
    count = Counter(frozenset(v) for v in by_x.values())
    possible = {tuple(frozenset(col) for col in zip(*group)) for group in count}
    return (len(by_x), len(full), (len(full)-1).bit_length(), len(count),
            (len(count)-1).bit_length(), len(possible)), count


def classify(data):
    grouped = {}
    for f, n in product(range(16), range(2, 10)):
        # The other laws in a family just complement outputs, complement all
        # input bits, or reverse the order of positions. These preserve counts.
        representative = family(f), n
        if representative not in grouped:
            result, weights = classes(*representative)
            grouped[representative] = result, weights if n <= 5 else None
        assert grouped[representative][0] == data[f, n]
        if n <= 5:
            yield f, n, grouped[representative][1]


def verify_cases():
    story = json.loads(Path("collisions.json").read_text())
    data = read("states")
    examples = [row for row in story["per_setting"]]
    assert [(e["f"], e["n"]) for e in examples] == sorted(
        k for k, v in data.items() if v[3] > v[5])
    assert story["first"] == examples[0]
    for item in examples:
        for side in ("left", "right"):
            words = set()
            for x in product(*[((0, 1) if b == "?" else (int(b),)) for b in item[side]]):
                words.add("".join(map(str, word_image(item["f"], x))))
            margin = "".join(col[0] if len(set(col)) == 1 else "?" for col in zip(*words))
            assert margin == item["summary"]
            assert (item["reports"] in words) == item[side+"_possible"]
        assert item["left_possible"] != item["right_possible"]
    demo = subprocess.run([sys.executable, "-I", "-S", "-B", "takeover.py"],
                          input=Path("example.txt").read_bytes(), check=True, capture_output=True)
    assert not demo.stderr and demo.stdout.decode().splitlines() == story["replies"] == ["11", "11", "10"]
    return len(examples)


def run():
    states, transfer = read("states"), read("transfer")
    assert len(states) == 128 and len(transfer) == 64
    with Path("widths.csv").open(encoding="utf-8", newline="") as f:
        accepted = {(int(r["f"]), int(r["n"])): int(r["compatible"]) for r in DictReader(f)}
    for f, n, weights in classify(states):
        compatible = rejected = 0
        for group, multiplicity in weights.items():
            views = set()
            for y in group:
                views.update(product(*[(v, None) for v in y]))
            compatible += multiplicity*len(views)
            rejected += 2*(3**(n-1)-len(views))
        assert compatible == accepted[f, n]
        runs = len(weights)*2*3**(n-1)
        updates = len(weights)*4*(n-1)*3**(n-2)
        assert transfer[f, n] == (len(weights), runs, updates, runs+updates, rejected)
    return sum(r[0] for r in states.values()), tuple(map(sum, zip(*transfer.values()))), verify_cases()


if __name__ == "__main__":
    print(run())
