"""Checks on frozen rows, including the post hoc first-arrival contrast."""

from collections import Counter, defaultdict
import json

from firstfork import diff, locate
from holdaudit import HERE, rows, require, score
from reachcheck import replay


def position(equalities):
    result = locate(equalities)
    require(result["gap"] is None, "all comparisons should be known")
    return 0 if result["first"] is None else result["first"]+1


def paired_history(left, right):
    # Equal personal arrival times. The same mask is applied in each world.
    def visible(record):
        return [[int(w), None if fee == "-" else int(fee)]
                for w, fee in zip(record["x"], record["read"], strict=True)]

    x, y = visible(left), visible(right)
    cell = diff(x, y)
    require(cell is None or cell[1] == 1, "action changed before receipt")
    clue = 0 if cell is None else cell[0]+1
    seen = position([x[:i] == y[:i] for i in range(11)])
    split = position([a[0] == b[0] for a, b in zip(x, y, strict=True)])
    for item in (left, right):
        recorded = tuple(int(item[key]) for key in ("clue", "seen", "split"))
        require(recorded == (clue, seen, split), "first difference mismatch")
    require(not split or 0 < seen <= split, "unexplained action")
    return bool(clue), bool(seen), bool(split)


def prefix(row):
    return {"elapsed": [[int(w)+int(c) for w, c in zip(row[a][:5], row[b][:5], strict=True)]
                         for a, b in (("x", "bill"), ("y", "peer"))]}


def histories():
    tally, earlier, delayed = Counter(), Counter(), Counter()
    for name in ("dev.csv", "held13.csv", "held19.csv"):
        pending, base = {}, {}
        for row in rows(name):
            key = tuple(row[s] for s in "period prior heat focus early arm".split())
            if row["shift"] == "0":
                pending[key] = row
            else:
                clue, seen, split = paired_history(pending.pop(key), row)
                tally.update(pairs=1, clue=clue, seen=seen, split=split)

            if name == "dev.csv":
                continue
            case = key[:-1]+(row["shift"],)
            if row["arm"] in ("now", "keep"):
                base.setdefault(case, {})[row["arm"]] = prefix(row)
            if row["arm"] == "B" and row["shift"] == "1":
                j, k = int(row["stop"]), int(row["old"])
                if j:
                    require(6 <= k == j-1, "release without previous evidence")
                    event = row["early"][j-7]
                    delayed["cue"+event] += 1
                    delayed["joint"+event] += int(row["joint"])
                else:
                    delayed["none" if not k else "last" if k == 11 else "unused"] += 1
        require(not pending, "unpaired rows")
        for (_, u, h, _, _, _), costs in base.items():
            original = score(costs["keep"], costs["now"])
            require(original["joint"] == 1, "habit did not help both")
            pair = original["save0"], original["save1"]
            want = ((1, 4), (1, 3), (2, 3))[int(h)] if int(u) else (6, 6)
            require(pair == want and bool(original["lost"]) == bool(int(u)), "training costs")
            earlier[pair] += 1
    require(tally == dict(pairs=23320, clue=15968, seen=15508, split=8182), tally)
    require(earlier == {(6, 6): 1536, (1, 4): 512, (1, 3): 512, (2, 3): 512}, earlier)
    require(delayed == dict(cue0=496, joint0=496, cue1=248, joint1=228,
                            none=528, last=16, unused=248), delayed)
    print("Compared paired histories", dict(tally))
    print("Held prefix joint savings", dict(earlier))


def safe_sets():
    cases = json.loads((HERE/"limits.json").read_text())["options"]
    for pair in ("aliased", "absent"):
        for r in (0, 1):
            safe = {(x["early"], x["wait"]): x["clue"] for x in cases
                    if x["safe"] and x["slope"] == r and x["pair"] == pair}
            visible = pair == "aliased" and r == 1
            require(safe == {(0, 2): visible, (0, 3): False,
                             (1, 0): False, (1, 3): visible}, safe)


def release(row, arm="C"):
    mask = int(row[arm+"_x"], 16)
    return next((i+1 for i in range(5, 11) if not mask & (1 << i)), 0)


def attribution():
    # Compare existing calendars differing only at the first new early job.
    # A replacement may have been the counterpart of several different calendars.
    fields = "prior old heat shift focus".split()
    table = {(*map(int, (row[s] for s in fields)), row["word"]): row
             for row in rows("classes.csv") if row["slope"] == "1"}
    require(len(table) == 4608, "wrong calendar count")
    kinds, single, transfer, timing = Counter(), Counter(), Counter(), Counter()
    for (u, a, h, b, d, word), row in table.items():
        available = int(row["free"])
        first = release(row)
        due = available+1 if 0 < available < 11 else 0
        require(due == first, "passive frontier")
        before = release(row, "Chide")
        control = table[u, a, h, b, d, word.replace("1", "0", 1)]
        matched = release(control)
        kinds[before != first, matched != first] += 1
        if first:
            require(b and h, "unsupported release")
            require(release(row, "Ctrigger") != first, "trigger edit")
            require(int(row["C_x"], 16) == (1 << (first-1))-4, "incorrect waiting prefix")
        if not (h == 1 and b):
            require((before != first) == bool(h == 2 and b and word[0] == "1"),
                    "unexpected effect from removing the receipt")
            require(matched == first, "unexplained calendar change")
            continue

        event = word.index("1")+6 if "1" in word else 0
        require(event == available, "incorrect one-tick signal")
        if not first:
            timing["absent" if not event else "terminal"] += 1
        else:
            require(before == matched and (not matched or matched > first), "late or absent")
            timing["later" if matched else "gone"] += 1
        expenses = [replay(1, u, a, h, b, word, arm, 0)[1] for arm in ("C", "keep")]
        result = score(*expenses)
        require(result["clean"], "job slowed down")
        if first:
            require(result["save0"] > 0, "missing focal gain")
            require(result["joint"] == ("0" in word[first-6:]), "partner benefit")
            transfer.update(joint=result["joint"], focal=result["save0"], peer=result["save1"])
        if word.count("1") == 1:
            single.update(n=1, acted=bool(first), joint=result["joint"], terminal=event == 11)
    require(kinds == {(False, False): 3480, (True, False): 384, (True, True): 744}, kinds)
    require(timing == dict(absent=12, terminal=12, gone=120, later=624), timing)
    require(transfer == dict(joint=684, focal=6192, peer=3096), transfer)
    require(single == dict(n=72, acted=60, joint=60, terminal=12), single)
    print("First release changed by receipt hiding and calendar replacement", dict(kinds))
    print("One early job with one tick of residual heat and a late peer", dict(single))


def check():
    histories()
    safe_sets()
    attribution()


if __name__ == "__main__":
    check()
