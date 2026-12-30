"""Read-only verification of the published material in this directory."""

import csv
from hashlib import sha256
from io import StringIO
import os
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True

import battery
import explain
import grid
import test_viewgroups


ROOT = Path(__file__).resolve().parent


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def inventory():
    names = set()
    for line in Path("SHA256.txt").read_text(encoding="ascii").splitlines():
        digest, name = line.split("  ")
        file = Path(name)
        need(name == file.name and name not in names and not file.is_symlink(), name)
        need(sha256(file.read_bytes()).hexdigest() == digest, "digest: "+name)
        names.add(name)
    actual = {p.name for p in ROOT.iterdir() if not p.name.startswith(".")
              and p.name != "__pycache__"}
    need(names | {"SHA256.txt"} == actual, "unexpected inventory")
    return names


def engine():
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_viewgroups)
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    need(result.wasSuccessful() and result.testsRun == 19, "unit tests")
    grid_count = sum(grid.check())
    need(grid_count == 111151, "engineering grid")
    print("Engineering", result.testsRun, grid_count, flush=True)


def examples():
    key = explain.parse_case(explain.DEFAULT)
    stream = list(explain.timeline(key, 68))
    need([stream[n][-1] for n in (17, 26, 66, 67)] == [-22, -40, 0, 1], "late reversal")
    need(all(x[3:7] == y[3:7] for x, y in zip(stream[27:47], stream[47:67])),
         "development recurrence")
    need(all(sum(row[6])-sum(row[5]) == 1 for row in stream[27:]), "per-round net")
    need(sum(1 for _ in explain.jobs(stream)) == 681, "job list")
    pair = []
    for name, effect in (("111_001_011_001_16", -2), ("111_001_011_010_16", 36)):
        history = list(explain.timeline(explain.parse_case(name), 157))
        need([history[n][-1] for n in (17, 36, 96, 156)] ==
             [-3, -29, -29+effect, -29+2*effect], name)
        need(all(x[3:7] == y[3:7] for x, y in zip(history[37:97], history[97:157])),
             "return of the state")
        pair.append(history)
    for a, b in zip(*pair):
        need(a[1][:4] == b[1][:4] and
             all(x[:-1] == y[:-1] for x, y in zip(a[3:7], b[3:7])), "upstream equality")
    print("Illustrations and recurring differences checked", flush=True)


def held_claims(batch):
    def read(name):
        return csv.DictReader(StringIO(batch[name].decode("ascii")))

    steeper, delayed, reversal = [], [0, 0, 0], []
    for file in sorted(batch):
        if not file.startswith("cases_"):
            continue
        for r, tail in zip(read(file), read(file.replace("cases_", "free_")), strict=True):
            h = int(r["h"])
            if r["act"] == "1":
                trace = bytes.fromhex(r["L"])
                collision = next((j-h for j in range(h+1, 18) if trace[j] & 64), 0)
                delayed[collision] += 1
            if r["valid"] != "1":
                continue
            c, d, e = (int(r[p+"_total"]) for p in "CDE")
            if 0 < c < d < e:
                steeper.append(("_".join(r[k] for k in "bcdeh"), c, d, e))
            if all(int(r[p+"_slower"]) == 0 for p in "ABCDE"):
                if sum(int(tail["cycle_"+p]) for p in "ABCDE") > 0:
                    reversal.append(h)
    need(steeper == [("111_101_100_110_6", 1, 4, 13),
                     ("111_101_100_110_9", 1, 2, 9)], "increasing losses")
    need(delayed == [2592, 4752, 2160], "first collision")
    need(sorted(reversal) == [14]*3+[15]+[16]*11, "late-only pattern")


def main():
    os.chdir(ROOT)
    names = inventory()
    battery.verify_freeze()
    engine()
    examples()
    count = 0
    for length, tag in ((2, "dev_"), (3, "hold_")):
        print("Regenerating", tag, flush=True)
        data = battery.build(length)
        need({tag+file for file in data} == {name for name in names if name.startswith(tag)},
             "data coverage")
        for name, content in data.items():
            need(content == Path(tag+name).read_bytes(), tag+name)
        count += len(data)
        print("Matched bytes", len(data), "files. Checking independent queues.", flush=True)
        battery.check(data, length)
        if length == 3:
            held_claims(data)
    need(count == 66 and names == inventory(), "final inventory")
    print("OK. Matched", count, "data files and all", len(names)+1, "published files.")


if __name__ == "__main__":
    main()
