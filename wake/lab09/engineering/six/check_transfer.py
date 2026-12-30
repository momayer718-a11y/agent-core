"""Independent response formulas with calendar replay and paired suffix checks."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import audit

MODES = ("type", "lock", "keep", "forward", "reverse", "both",
         "mask_forward", "mask_reverse", "mask_both")


def expectation(method, i, first, w, p, connected):
    if method == "keep":
        return 1
    if not connected or first < 0 or i <= first:
        return 0
    if method == "lock":
        return 1
    # Past the first equal pair. A normal turn with the habitual wait
    # cannot collide. The early turn stores the most recent peer advance
    # on an early job, overwritten at most once by a transfer.
    if w[i] == "0":
        if method in ("forward", "both") and w[first] == "1":
            return 1
        return int(any(w[t] == p[t] == "0" for t in range(first, i)))
    last_early = w.rfind("1", first, i)
    if last_early >= 0:
        return int(p[last_early])
    return int(method in ("reverse", "both") and w[first] == "0")


def check_trace(row, m, w, p, rejoined, first):
    word = row[m]
    # Check the complete prefix and the learned retirement of the habit.
    audit.replay("1010", "1010", [True]*5+[False]*4, word[:9],
                 "keep" if m == "keep" else "two", offset=37)
    seq = audit.decode(word[9:])
    assert len(seq) == len(w)
    for i, (wait, dw, dp) in enumerate(seq):
        prescribed = expectation(m, i, first, w, p, rejoined)
        assert wait == prescribed, (row["case"], m, i)
        assert audit.calendar(-int(w[i]), -int(p[i]), wait, rejoined) == (dw, dp)
    return seq


def audit_pair(stem, rows):
    pair = json.loads(Path(stem+"pair.json").read_bytes())
    assert set(pair) == {"0", "1"}
    left, right = pair["0"], pair["1"]
    assert left["B"] == right["B"] and left["B"][:2] == "10"
    assert left["A"][:2] == "10" and right["A"][:2] == "11"
    assert left["A"][2:] == right["A"][2:]
    assert left["lead"] == right["lead"] == 0
    for r in pair.values():
        assert {k: str(v) for k, v in r.items()} == rows[r["case"]]
    assert left["type"][:10] == right["type"][:10] == left["forward"][:10]
    assert audit.price(left["type"], left["forward"])["both"]
    assert audit.price(right["type"], right["forward"])["harmed"]
    for r, prefer_wait in ((left, True), (right, False)):
        old, new = (sum(audit.decode(r[m])[10][:2]) for m in ("type", "forward"))
        assert (old > new) == prefer_wait and old != new


def run(stage):
    n = {"dev": 4, "test": 6}[stage]
    stem = "transfer_"+stage+"_"
    scores, events = defaultdict(Counter), defaultdict(Counter)
    rows_total = count = 0
    for wire in ("rejoin", "stay"):
        rows = audit.read(stem+wire)
        assert len(rows) == 2*4**n
        rows_total += len(rows)
        for c, row in enumerate(rows):
            a, b = divmod(c//2, 2**n)
            expected = format(a, f"0{n}b"), format(b, f"0{n}b")
            assert (row["A"], row["B"]) == expected
            assert int(row["case"]) == c and int(row["lead"]) == c % 2
            w, p = audit.ordered(row)
            band = "burst" if a & (a >> 1) or b & (b >> 1) else "spaced"
            assert row["band"] == band
            mirror = rows[2*(b*2**n+a)+1-c % 2]
            assert all(row[k] == mirror[k] for k in row if k not in ("case", "A", "B", "lead"))
            at = audit.initial(i for i in range(n) if w[i] == p[i]) if wire == "rejoin" else -1
            category = "none" if at < 0 else ("ordinary" if w[at] == "0" else "early")
            assert row["source"] == category and int(row["first"]) == at
            raw = {m: check_trace(row, m, w, p, wire == "rejoin", at) for m in MODES}
            count += len(MODES)
            base = raw["type"]
            assert row["both"] == row["reverse" if category == "ordinary" else "forward"]
            for method in MODES:
                whole = audit.price(row["type"], row[method])
                suffix = audit.price(row["type"][9:], row[method][9:])
                if method.startswith("mask_"):
                    assert row[method] == row["type"]
                for tag in (band, "all"):
                    scores[wire, tag, "all", method].update(whole)
                    scores[wire, tag, "suffix", method].update(suffix)
                if method == "type":
                    continue
                tr = raw[method]
                changes = [j for j, cell in enumerate(tr) if cell != base[j]]
                k = audit.initial(changes)
                assert int(row[method+"_change"]) == k
                first_d = sum(tr[k][:2])-sum(base[k][:2]) if k >= 0 else 0
                for tag in (band, "all"):
                    events[wire, tag, method].update(
                        runs=1, none=at < 0, early=category == "early", ordinary=category == "ordinary",
                        terminal=at == n-1, changed=k >= 0, moves=len(changes),
                        more_than_one=len(changes) >= 2, first_slower=first_d > 0,
                        first_faster=first_d < 0, w_lost=whole["slowW"] != 0,
                        p_lost=whole["slowP"] != 0, clean_both=whole["cleanBoth"], harmed=whole["harmed"])
        if wire == "rejoin":
            audit_pair(stem, rows)
    audit.verify_table(stem+"scores", "wire group scope method", scores)
    audit.verify_table(stem+"events", "wire group method", events)
    return {stem+"audit.csv": audit.sheet("rows traces jobs mirrored",
                                         [(rows_total, count, count*2*(n+9), rows_total)])}
