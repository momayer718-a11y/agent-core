"""Reconstruct both batches in memory, then check the independent event queues."""

from hashlib import sha256
import os
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True

import battery
from clockwork import check, read
import explain
import grid
from echoes import audit_echo, contacts
from overlap import join, rhythms
from receipts import expand
import test_maskvote


ROOT = Path(__file__).resolve().parent


def inventory():
    names = set()
    manifest = Path("SHA256.txt")
    check(not manifest.is_symlink(), "manifest")
    for line in manifest.read_text(encoding="ascii").splitlines():
        digest, name = line.split("  ")
        file = Path(name)
        check(name == file.name and name not in names and not file.is_symlink(), name)
        check(sha256(file.read_bytes()).hexdigest() == digest, "digest: "+name)
        names.add(name)
    actual = {p.name for p in ROOT.iterdir() if not p.name.startswith(".")
              and p.name != "__pycache__"}
    check(names | {manifest.name} == actual, "unexpected inventory")
    return names


def engine():
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_maskvote)
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    check(result.wasSuccessful() and result.testsRun == 21, "unit tests")
    small, large = grid.check()
    check(small == [(7, 7), (21, 42), (111, 555), (1057, 16912), (17031, 1107015)],
          "small grid")
    check(large == (4096, 4096, 531441), "large grid")
    print("Engineering", result.testsRun, sum(n for _, n in small), large, flush=True)


def examples():
    for model in ("X", "Y", "Z"):
        at, old, _, proof, _ = explain.pulse(mode=model)
        check(at == 37 and old, "old waiting must have helped")
        check(proof == [-1, 0, -1, 0, -1, 2, 15, 3, 3, 3, -1, 0, -1, 0, 0, 0, 2, 4],
              "delayed burden")
    left = explain.pulse("011_100_000_1_1", "C1", "K", 37)
    right = explain.pulse("011_100_001_1_1", "C1", "K", 37)
    check(left[2] == right[2] and left[3][:4] == right[3][:4] == [-1, 0, -1, 0],
          "identical local evidence")
    check((left[3][-2:], right[3][-2:]) == ([-2, -4], [-2, 2]), "opposite risk labels")
    at, old, _, strong, _ = explain.pulse("110_001_000_0_4", "D1", "Y")
    check(at == 37 and old and strong[-4:] == [0, 0, 2, 4] and strong[9] < 4,
          "strong development example")
    for mode in ("Y", "K"):
        own = explain.pulse("1111_0000_1000_0_0", "D1", mode, 53)
        check(own[3][-4:] == ([-1, 0, 0, 2] if mode == "Y" else [1, 0, 0, -2]),
              "changed prior state")
    a = explain.pulse("1111_0000_0010_0_4", "D1", "K", 46)
    b = explain.pulse("1111_0001_0010_0_4", "D1", "K", 46)
    check(a[1] and b[1] and a[2] == b[2] and a[3][:4] == b[3][:4] == [-2, 0, 1, 0],
          "same local experience in holdout")
    check(a[3][-1] == 2 and b[3][-1] == 0 and b[3][4] == 14, "conflicting outcomes")


def report_numbers(raw, length, products):
    """Check the nested example and total rows quoted in the report."""
    def take(data, file, **match):
        rows = [row for row in read(data, file) if all(row[k] == v for k, v in match.items())]
        check(len(rows) == 1, (file, match))
        return rows[0]

    def expect(row, columns, values):
        check(tuple(int(row[k]) for k in columns.split()) == values, (row, values))

    example = take(products, "intersection_"+str(length)+".csv", route="D1", model="Y")
    expect(example, "inputs old first reuse both_now upstream_clean downstream_risk",
           (3000, 992, 476, 303, 274, 202, 6) if length == 3 else
           (11520, 3856, 2796, 963, 898, 726, 0))
    if length == 3:
        check(example["first_risk"] == "110_001_000_0_4.37.40", "first strong example")
        return
    for route, values in (("C1", (320, 640, 280, 560, 320, 640)),
                          ("D1", (640, 1280, 424, 0, 640, 0))):
        group = take(products, "rhythms_4.csv", route=route, scope="all", rhythm="1111_0000")
        expect(group, "risk other Y_block_risk Y_block_other Z_block_risk Z_block_other", values)
        other = take(products, "rhythms_4.csv", route=route, scope="all", rhythm="other")
        check(int(other["risk"]) == 0, "other rhythms")
    odd = take(products, "contacts.csv", type="odd")
    expect(odd, "inputs old used Z_diff up down flat", (40, 4, 640, 408, 40, 0, 0))
    check(sorted(int(row["Z_actual_D"]) for row in read(products, "echo.csv")
                 if row["type"] == "odd") == [7]*8+[9]*12+[11]*8+[13]*12,
          "odd phase cost range")
    for action, values in (("learn_K-R", (88580, 46080)), ("learn_X-K", (-55736, 864)),
                           ("test_X-N", (-46764, -92160)), ("test_X-P", (26354, -38808))):
        for party, value in zip("AB", values):
            cost = take(raw, "x_bills.csv", route="D1", comparison=action, party=party)
            check(int(cost["delta"]) == value, "cost contrast")


def supplementary(raw, length):
    products = {"intersection_"+str(length)+".csv": join(raw, length),
                "rhythms_"+str(length)+".csv": rhythms(raw, length)}
    if length == 4:
        echo = audit_echo(raw)
        products.update({"echo.csv": echo, "contacts.csv": contacts(raw, echo)})
    for name, content in products.items():
        check(content == Path(name).read_bytes(), name)
    report_numbers(raw, length, products)
    return len(products)


def reports(raw, length):
    total = {3: 3000, 4: 11520}[length]
    control = {}
    for name in ("filter.csv", "z_screen.csv"):
        for row in read(raw, name):
            route, scope = row["route"], row["scope"]
            r, s, high, low = [int(row[k]) for k in
                               ("reject_risk", "reject_safe", "risk", "safe")]
            check(0 <= r <= high and 0 <= s <= low and low-s == int(row["keep_safe"]),
                  "cohort limits")
            check(high+low == int(row["good_x"]), "screen coverage")
            if scope == "all" and name == "filter.csv":
                check(int(row["seen"]) == total*4*length, "regular decisions")
            if route == "C0":
                check(r == s == 0, "C0 must not veto")
            key = route, scope
            check(control.setdefault(key, (high, low)) == (high, low), "matched cohorts")
            verdict = ("undetermined" if not high or not low else
                       "pass" if r*low > s*high and 2*s <= low else "fail")
            if scope == "all":
                print(name, route, (r, high), (s, low), verdict, flush=True)
    check(len(control) == 6, "missing screen")
    for row in read(raw, "law.csv"):
        check(int(row["rule_errors"]) == int(row["odd_errors"]) == 0, "C dynamics")
        if length == 4 and row["subset"] == "suitable":
            check(int(row["C_up"]) == int(row["C_down"]) == 0, "C price")
    for row in read(raw, "certificate.csv"):
        check(int(row["false_clear"]) == 0, "C1 certification")


def main():
    os.chdir(ROOT)
    names = inventory()
    check(len(names) == 196 and sha256(Path("FROZEN.txt").read_bytes()).hexdigest() ==
          "b00a12b15e1dddaff12bbf28f0dc96e385f1a874758298980cbd74378c249cd9",
          "frozen methods")
    battery.verify_freeze()
    engine()
    examples()
    count = 0
    for length, tag in ((3, "dev_"), (4, "hold_")):
        raw = battery.generate(length)
        encoded = battery.encode(raw) if length == 4 else raw
        files = {name[len(tag):] for name in names if name.startswith(tag)}
        check(set(encoded) == files, "data file coverage")
        for name in files:
            check(encoded[name] == Path(tag+name).read_bytes(), tag+name)
        if length == 4:
            check(expand({n: Path(tag+n).read_bytes() for n in files}) == raw,
                  "restore published receipts")
        extra = supplementary(raw, length)
        count += len(files)+extra
        print("Matched", tag, len(files), "tables and", extra, "audits", flush=True)
        reports(raw, length)
        battery.independent(raw, length)
        del raw, encoded
    check(count == 167 and names == inventory(), "final inventory")
    print("OK. Matched", count, "tables and verified", len(names)+1, "published files.")


if __name__ == "__main__":
    main()
