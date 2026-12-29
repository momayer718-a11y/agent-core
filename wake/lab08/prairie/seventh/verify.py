"""Rebuild all public tables and figures. Run with python3.14 -B verify.py."""
import sys

sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit("Assertions are part of this verifier. Do not use -O.")

import csv
from fractions import Fraction
from io import StringIO
from pathlib import Path
import re
from xml.etree import ElementTree

import calendar_test
import duration
import figure
import replay_swap
import reviews
import swap
import ten
import trades
import upper

HERE = Path(__file__).resolve().parent


def data(name, expected):
    actual = (HERE / name).read_bytes()
    if expected.encode("utf-8") != actual:
        raise ValueError("Recomputed bytes differ: " + name)
    if name.endswith(".svg"):
        ElementTree.fromstring(actual)


def ingest(rows, results):
    for name, text in results.items():
        assert name not in rows
        data(name, text)
        rows[name] = list(csv.DictReader(StringIO(text)))


def calendar(witness):
    return tuple(tuple(map(int, word)) for word in witness.split("-"))


def ten_checks(rows):
    entries = rows["ten_bounds.csv"]
    assert [int(x["numerator"]) for x in entries] == [110, 112, 120, 128, 130]
    for record in entries:
        plan = calendar(record["witness"])
        calendar_test.check_round(plan)
        assert plan[0] == ten.FIRST
        assert calendar_test.run(ten.INITIAL, plan)[1] == int(record["numerator"])
    plan = calendar(entries[-1]["witness"])
    assert [i for i, (a, b) in enumerate(zip(plan, plan[1:]), 1)
            if not calendar_test.connected(a, b)] == [4]
    base = calendar(entries[0]["witness"])
    article = (HERE / "TEN.md").read_text(encoding="utf-8")
    vals = ten.INITIAL
    for day, matching in enumerate(plan, 1):
        vals = [x + vals[j] for x, j in zip(vals, matching)]
        edges = [(i, j) for i, j in enumerate(matching) if i < j]
        meetings = "　".join(str(i) + str(j) for i, j in edges)
        amounts = "　".join(str(vals[i]).replace("-", "−") for i, j in edges)
        d = Fraction(sum(v for v in vals if v > 0), 1 << day)
        ref = Fraction(calendar_test.run(ten.INITIAL, base[:day])[1], 1 << day)
        if f"|{day}|{meetings}|{amounts}|{d}|{ref}|" not in article:
            raise ValueError(f"Day {day} of the printed ten-person example does not match")
    assert sum(int(x["trials"]) for x in rows["ten_search.csv"]) == 23647671
    assert sum(int(x["checks"]) for x in rows["ten_check.csv"]) == 10897945
    assert sum(int(x["multiplicity"]) for x in rows["ten_check.csv"]) == 159232
    assert rows["ten_total.csv"][0]["ordered"] == "470617620480"


def swap_checks(rows):
    records = rows["swap.csv"]
    assert len(records) == 60
    assert sum(r["family"] == "far" for r in records) == 8
    assert sum(r["meeting_before"] != r["meeting_after"] for r in records) == 8
    assert sum(int(r["direct_basis"]) for r in records) == 1216
    assert sum(r["flat_day"] != r["second"] for r in records) == 1
    largest = next(r for r in records if r["n"] == "4096" and r["family"] == "far")
    assert [int(largest[k]) for k in ("first", "second", "meeting_before", "meeting_after",
                                     "new_zero", "flat_day")] == [2057, 3584, 3839, 3839, 2057, 3584]
    assert (int(largest["old_num"]) * 10 ** 12) >> int(largest["power"]) == 999637381898
    assert rows["swap_history.csv"][-1]["old_a"] == "970949465"
    return replay_swap.replay(records, rows["swap_history.csv"])


def check_links():
    # No links out of this directory are needed for the report or proofs.
    for path in HERE.glob("*.md"):
        for dest in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if "/" in dest or not (HERE / dest).is_file():
                raise ValueError("Unresolved local link in " + path.name)


def main():
    rows = {}
    ingest(rows, calendar_test.tables())
    reviews.first_batch(rows)
    print("1/5  Exact census: 299570 completions. Circle calendars: 1542.", flush=True)

    ingest(rows, trades.tables())
    reviews.local_trades(rows)
    print("2/5  2196 date sets, 326682 assignments. Above at end: 0.", flush=True)

    ingest(rows, ten.search())
    prefixes = [list(map(int, r.values())) for r in rows["ten_prefixes.csv"]]
    ingest(rows, upper.independent(prefixes, 130))
    ten_checks(rows)
    print("3/5  Ten people: 460 prefix orbits. Exact maximum: 65/256.", flush=True)

    records = [list(r.values()) for r in rows["ten_bounds.csv"]]
    ingest(rows, duration.tables(records))
    reviews.time_checks(rows)
    print("4/5  Halving times: 11 sizes. Four ten-person trials of 20 rounds.", flush=True)

    ingest(rows, swap.tables())
    profiles = swap_checks(rows)
    print("5/5  Replayed 60 calendar pairs. All reach exact zero after the swap.", flush=True)

    data("ten.svg", figure.ten_chart(rows["ten_bounds.csv"][-1]["witness"]))
    data("profile.svg", figure.profiles_chart(profiles))
    assert len(rows) == 15
    check_links()
    print("OK  All 15 CSV tables and 2 SVG figures match byte for byte.")


if __name__ == "__main__":
    main()
