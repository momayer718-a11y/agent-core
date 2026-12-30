"""Explanatory audit of the held rhythm 1111 / 0000, selected after inspection."""

from collections import Counter
import csv
from io import StringIO

from clockwork import check, read


def waits(receipts):
    return sum(bool(q & 2) for q in receipts)


def price(q):
    return 2+int(bool(q & 2))+(q & 1)


def audit_echo(data):
    fixed = {}
    for rec in read(data, "fixed_1111.csv"):
        if rec["route"] == "D1" and rec["c"] == "0000":
            check(int(rec["nowA"]) < 0 and int(rec["nowB"]) <= 0, "upstream")
            check(rec["period"] == "20" and rec["loopC"] == "0", "period")
            fixed[rec["d"], int(rec["h"]), int(rec["n"])] = int(rec["loopD"])
    check(len(fixed) == 480, "physical coverage")
    counts = Counter()
    out = StringIO()
    lines = csv.writer(out, lineterminator="\n")
    lines.writerow(["case", "old", "type", "block_waits", "K_waits", "K_echo",
                    "single_D", "jobs", "Y_block", "Z_block", "Z_actual_block",
                    "Z_flip", "Z_actual_D", "Z_slower_D", "Z_faster_D"])
    tables = (read(data, v+"_1111.csv") for v in ("x", "y", "z"))
    for x, y, z in zip(*tables, strict=True):
        _, c, d, s, h = x["case"].split("_")
        if c != "0000" or x["route"] != "D1":
            continue
        h = int(h)
        check(y["case"] == z["case"] == x["case"] and y["route"] == z["route"] == "D1",
              "echo index")
        k = bytes.fromhex(x["K"])
        own = bytes.fromhex(z["Z"])
        opinion = bytes.fromhex(y["XK"])
        second = bytes.fromhex(y["YK"])
        since = [j for j in range(4, 63) if j % 5 == h and k[j] & 64]
        refs = dict(zip(since, bytes.fromhex(z["shadow_refs"]), strict=True))

        # The two ten-job blocks start at a short job taking C into wait zero.
        blocks = [j for j in range(26, 46) if j % 5 == h and not k[j] & 4]
        check(len(blocks) == 2 and blocks[1]-blocks[0] == 10, "two alternating blocks")
        w = []
        types = set()
        for j in blocks:
            count = waits(k[j:j+10])
            w.append(count)
            if d.count("1") == 1:
                r = next(a for a in range(1, 5) if d[(j+a) % 4] == "1")
                types.add("even" if r % 2 == 0 else "odd")
                split = waits(k[j:j+5]), waits(k[j+5:j+10])
                check(split == ((1, 1), (2, 0), (1, 2), (2, 0))[r-1], "ten-job wait table")
                lag = [p for p in range(10) if k[j+p] & 16]
                check(lag == ([2] if r == 2 else []), "ten-job return table")
            else:
                types.add(d)
        check(len(types) == 1 and sum(w) == waits(k[46:]), "stable origin")
        group = types.pop()
        expect = {"even": 2, "odd": -2, "0000": 0, "1111": 0}[group]
        echo = sum(bool(v & 16) for v in k[46:])
        check(echo == int(group == "even"), "return count")

        ordinary = [i for i in range(46, 66) if i % 5 != h]
        for n in ordinary:
            check(fixed[d, h, n] == expect, "single D sign")
            check(opinion[n-46] & 1 and opinion[n-46] & 120 == 8, "empty projection")
            past = [j for j in since if j+3 <= n][-6:]
            check(len(past) == 6, "history")
            warned = False
            for j in past:
                flag = d.count("1") == 1 and not k[j] & 4 and d[(j+2) % 4] == "1"
                check(not k[j-2] & 16 and bool(k[j+2] & 16) == flag, "which echo")
                check(refs[j] == j-3+128*flag, "match four jobs earlier")
                warned |= flag
            check(warned == (expect > 0), "recent warning")
            check(z["shadow"][n-46] == ("2" if warned else "1"), "veto")

        delta = [price(v)-price(u) for u, v in zip(k[46:], own[46:], strict=True)]
        counts[group] += 1
        lines.writerow([x["case"], y["old"], group, "+".join(map(str, w)), sum(w),
                        echo, expect, len(ordinary), sum(not second[i-46] & 1 for i in ordinary),
                        z["shadow"].count("2"), z["actions"].count("2"),
                        sum(a != b for a, b in zip(z["shadow"], z["actions"], strict=True)),
                        sum(delta), sum(v > 0 for v in delta), sum(v < 0 for v in delta)])
    check(counts == {"even": 40, "odd": 40, "0000": 20, "1111": 20}, "echo totals")
    return out.getvalue().encode("ascii")


def contacts(data, echo):
    """Count matches that mature during the window on actual Z histories."""
    stats = {}
    rows = iter(read({"roll": echo}, "roll"))
    for raw in read(data, "z_1111.csv"):
        b, c, d, s, h = raw["case"].split("_")
        if c != "0000" or raw["route"] != "D1":
            continue
        result = next(rows)
        check(result["case"] == raw["case"], "case order")
        z = bytes.fromhex(raw["Z"])
        due = [j+3 for j in range(4, 63) if j % 5 == int(h) and z[j] & 64]
        arrived = [ref for n, ref in zip(due, bytes.fromhex(raw["refs"]), strict=True)
                   if n >= 46]
        check(len(arrived) == 4, "matured short jobs")
        blocked = raw["actions"].count("2")
        jobs = raw["actions"].count("1")
        check(jobs+blocked == 16, "all ordinary opportunities proposed")
        mode = result["type"]
        if mode == "odd":
            check(jobs == 16 and blocked == 0, "odd phase actions")
            check(all(bool(q & 8) != bool(q & 4) for q in z[46:]), "C flips constantly")
            check(all(bool(q & 2) != bool(q & 1) if d[n % 4] == "1"
                      else bool(q & 2) == bool(q & 1) for n, q in enumerate(z[46:], 46)),
                  "D flips once per four")
            check(7 <= int(result["Z_actual_D"]) <= 13, "finite cost bounds")
        group = mode, blocked, sum(v != 0 for v in arrived), sum(v >= 128 for v in arrived)
        totals = stats.setdefault(group, Counter())
        diff = int(result["Z_actual_D"])
        totals.update(inputs=1, old=int(result["old"]), proposed=jobs+blocked, used=jobs,
                      Z_diff=diff, up=diff > 0, down=diff < 0, flat=diff == 0)
    check(next(rows, None) is None, "contact coverage")
    table = StringIO()
    csvout = csv.writer(table, lineterminator="\n")
    columns = "inputs old proposed used Z_diff up down flat".split()
    csvout.writerow(["type", "blocked_per_input", "found_of_four", "warn_of_four", *columns])
    for key, vals in sorted(stats.items()):
        csvout.writerow([*key, *(vals[k] for k in columns)])
    return table.getvalue().encode("ascii")
