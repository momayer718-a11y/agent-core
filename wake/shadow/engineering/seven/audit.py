"""Additional checks on the published records, including post hoc subgroups."""

from collections import Counter

from ledgercheck import as_tuple, consistent, ensure, opinion, rows, two_input_tables
from turncheck import contrast


def first_examples():
    wrong, compared, removed = Counter(), Counter(), Counter()
    examples = {}
    for row in rows("dev.csv"):
        q = as_tuple(int(row["stopped"], 16), 18)
        actions = as_tuple(int(row["M"], 16), 18)
        fast = slow = frozenset()
        for x, y, separate in zip(map(int, row["inputs"]), q, actions, strict=True):
            if separate:
                if not y:
                    wrong[len(consistent(3, fast, slow, False))] += 1
            elif y:
                slow = slow.union((x,))
            else:
                fast = fast.union((x,))
        def mistake(arm):
            return bool(int(row[arm], 16) & ~int(row["stopped"], 16))
        compared[mistake("M"), mistake("one")] += 1
        removed[mistake("M"), mistake("M_drop")] += 1
        if row["offset"] == "0" and row["stride"] == "5" and row["wire"] in ("34", "170"):
            examples[int(row["wire"])] = row

    ensure(wrong == {1: 464, 2: 12}, wrong)
    ensure(compared == {(False, False): 376, (False, True): 100, (True, True): 132}, compared)
    ensure(removed == {(False, False): 476, (True, False): 108, (True, True): 24}, removed)
    x, y = examples[34], examples[170]
    ensure(all(x[key] == y[key] for key in ("inputs", "M", "M_view", "M_receipts")),
           "different personal histories")
    ensure(x["M_receipts"] == "333634343434343434" and x["inputs"][5] == "7"
           and x["M_view"][5] == "S" and (34 >> 7 & 1) != (170 >> 7 & 1), "wrong joint vote")


def preceding_work():
    # Decide from all past true belt states as a stronger, hypothetical observer.
    # In the bounded class, the actual worker never needs to see a skipped bill.
    pool = set(two_input_tables(4))
    support = [{w for w in pool if w >> x & 1} for x in range(16)]
    count = Counter()
    for row in rows("held.csv"):
        xs = [int(s, 16) for s in row["inputs"]]
        q = as_tuple(int(row["stopped"], 16), 34)
        a = as_tuple(int(row["B"], 16), 34)
        live = pool
        past = []
        prior = pool
        for j, x in enumerate(xs):
            ensure(live and a[j] == int(live <= support[x]), "unnecessary bill or early use")
            if (2 < j < 18 and xs.index(x) == j and a[j+16]
                    and a[j-1:j+2] == q[j-1:j+2] == (0, 1, 0)
                    and row["B_view"][j-1] == "D" and prior-support[x]):
                count["previous"] += 1
                count["several"] += int(len(live) > 1)
                low = frozenset(xs[t] for t in past[:-1] if not q[t])
                high = frozenset(xs[t] for t in past[:-1] if q[t])
                ensure(past[-1] == j-1 and opinion(4, "B", x, low, high) != "S",
                       "preceding fast observation not necessary")
                if (row["wire"], row["offset"], row["stride"], j) == ("170", "4", "5", 9):
                    ensure(prior == {170, 204, 3084, 34952} and live == {170, 34952}
                           and prior-support[x] == {3084} and xs[j-1:j+2] == [2, 7, 12],
                           "wrong immediate example")
                    count["example"] += 1
            if not a[j]:
                past.append(j)
            prior = live
            live = live & support[x] if q[j] else live-support[x]
    ensure(count == dict(previous=414, several=92, example=1), count)
    print("The immediately preceding fast job mattered", dict(count), flush=True)


def unpack(row, label):
    bits, degree, notice = row[label].split(".")
    return int(bits, 16), int(degree), int(notice)


def recovery():
    # For the silent subset an unseen bill can matter only at a wrong action.
    # Cross-check every calendar, including those with no such encounter.
    tally = Counter()
    for row in rows("turns.csv"):
        w, o, s = [int(row[key]) for key in ("wire", "offset", "stride")]
        period = sum(((w >> ((o+s*j) % 16)) & 1) << j for j in range(16))
        if row["group"] != "silent":
            b, _, seen = unpack(row, "B")
            r, k, at = unpack(row, "R")
            ensure(seen == at and (not seen or seen <= 18), "inconsistent crossing")
            ensure((not at and b == r) or (at and k == 3 and r >> 34 == period), "ordinary repair")
            continue
        force = int(row["force"], 16)
        wrong = int(row["errors"], 16)
        q = sum(period << (16*t) for t in range(6))
        err = sum(wrong << (16*t) for t in range(6))
        touch = err & force
        expected = (touch & -touch).bit_length()
        b, _, bt = unpack(row, "B")
        r, degree, rt = unpack(row, "R")
        blind, _, ht = unpack(row, "blind")
        ensure(not (q & err) and blind == (q | err) & ~force and not ht, "concealed errors")
        ensure(rt == bt == expected and bool(touch) == (r >> 80 == period), "notice or recovery")
        ensure((rt and not (b >> rt)) or (not rt and b == r == blind), "fallback")
        if not rt:
            continue
        ensure(degree == 3 and not ((r ^ blind) & ((1 << rt)-1)), "edit before receipt")
        ensure(not ((r & ~q) >> rt) and not ((r ^ (q & ~force)) >> (rt+16)),
               "post-notice error or delayed learning")
        if row["schedule"] != "single":
            continue
        delta = contrast(as_tuple(q, 96), as_tuple(r, 96), as_tuple(blind, 96))
        gains = tuple(delta["saving"+str(k)] for k in range(3))
        peaks = tuple(delta["peak"+str(k)] for k in range(3))
        tally.update(touched=1, cheaper=int(min(gains) > 0), stricter=delta["joint"],
                     slow=delta["slower"], peak_up=int(max(peaks) > 0),
                     late_up=int(any(delta["late"+str(k)] > 0 for k in range(3))),
                     no_error=int(not (r & ~q)))
        if (w, o, s, rt) == (238, 0, 1, 14):
            ensure(gains == (30, 61, 62) and peaks == (2, 1, 1)
                   and (blind & ~r & q) == 1 << 21, "costly recovery")
            tally["example"] += 1
    ensure(tally == dict(touched=1608, cheaper=1608, stricter=893, slow=990,
                         peak_up=715, late_up=715, no_error=523, example=1), tally)
    print("One oversized job at a previously mistaken position", dict(tally), flush=True)


def check():
    first_examples()
    preceding_work()
    recovery()


if __name__ == "__main__":
    check()
