"""Read-only offline verification of this directory. Python 3.11 or later."""

from contextlib import redirect_stdout
from io import StringIO
from itertools import combinations, product
import json
from pathlib import Path
import runpy
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))

import audit
import boundary
import check_screens
import development
import study
import test_briefing


def require(ok, label):
    if not ok:
        raise AssertionError(label)


def compare(name, data):
    wire = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode("utf-8")
    require((HERE / name).read_bytes() == wire, "different data in " + name)


def engineering():
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_briefing)
    log = StringIO()
    result = unittest.TextTestRunner(stream=log).run(suite)
    require(result.wasSuccessful() and result.testsRun == 14 and not result.skipped, log.getvalue())
    demo = StringIO()
    with redirect_stdout(demo):
        runpy.run_path(str(HERE / "example.py"), run_name="__main__")
    for part in ("下一步  [box]", "可继续  [notes]", "等待上游  [box]",
                 "缺页  来源 [east] 第 2-3 条、第 7 条", "禁止重发"):
        require(part in demo.getvalue(), "example: " + part)
    counts = check_screens.check()
    require(counts == dict(prefixes=5040, reordered=7680, fresh=10), "screen domain")
    print("OK: 14 tests, example, 5040 arrivals/prefixes, 7680 plan orders, 10 fresh screens",
          flush=True)


def reader_order():
    # Different labels, repeated notes, and a permuted batch. Each answer
    # must follow only that instance's note and the observable remainder.
    wire = study.Wire()
    try:
        for notes in ([1, 0, 1, 1, 0], [0, 1, 1, 0, 1], [0], [1]):
            n = len(notes)
            wire.send("start", [["oldest"], "pair", ["a", "b", "c", "d"], notes])
            require(wire.ask([], n) == [None] * n, "premature answer")
            wire.send("reveal", [["b", "d"]] * n)
            require(wire.ask([], n) == [("a", "c")[x] for x in notes], "batch dependence")
    finally:
        wire.close()


def six_codes(rules):
    # Post-hoc check of the identity, not just the number, of the winners.
    for tag in ("A", "B"):
        rows = list(boundary.histories(tag, rules["training"][tag]["frozen"], 1, True))
        views = sorted({r[0] for r in rows})
        splits = {tuple(int(view[-1][0] in group) for view in views)
                  for group in combinations(boundary.IDS, 2)}
        optimal = {bits for bits in product((0, 1), repeat=len(views))
                   if boundary.certain(rows, dict(zip(views, bits, strict=True))) == 16}
        require(len(splits) == 6 and splits == optimal, "six balanced partitions")


def research():
    rules = development.build()
    compare("rules.json", rules)
    require(rules["singleton_only"] == ["newest", "oldest"] and not rules["mixed"],
            "unidentifiable and contradictory histories")
    reader_order()
    print("OK: 60 development histories and worker isolation check", flush=True)
    compare("study.json", study.run())
    counts = audit.check()
    compare("audit.json", counts)
    print("OK: 9 arms x 910608 opportunities, 90 cells, 8 batching cells and all codebooks",
          flush=True)
    results = boundary.run()
    compare("boundary.json", results)
    require(len(results) == 12, "boundary conditions")
    for row in results:
        i = row["position"] - 1
        score = (24, 16, 0)[i]
        require(row["best"] == score and row["binary"]["scores"] == [score, 0, 24-score],
                "binary results")
        upper = (24, 24, 0)[i]
        require(row["entire_view"] == upper and row["ternary"]["scores"] == [upper, 0, 24-upper],
                "three messages and full view")
    six_codes(rules)
    print("OK: 12 conditions x 4096 binary encodings, rival masks and six optimal codes",
          flush=True)


if __name__ == "__main__":
    engineering()
    research()
    print("OK")
