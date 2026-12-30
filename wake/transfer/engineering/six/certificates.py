"""Additional checks on the recurrent comparison, sign reversals and reset map."""

import csv
from io import StringIO
from collections import Counter, defaultdict

from audit_tail import lower_bound
from clockcheck import clock, require, words


def truth_table():
    # Explore each reachable relative separation at an isolated interface.
    for r in range(-1, 4):
        for p in (0, 1):
            diff = r-p
            outcomes = []
            for w in (0, 1):
                _, elapsed, _ = clock((0, 3, 1+p, 2, 3), (1, 0, w, 0, 0), 1, 1+r)
                outcomes.append(elapsed[2]-2-w)
            expected = [1, 0] if diff == 0 else [0, 1] if diff == 1 else [0, 0]
            require(outcomes == expected, ("map", r, p))


def rows(payload, name):
    return csv.DictReader(StringIO(payload[name].decode("ascii")))


def independent_signs(payload, length):
    truth_table()
    found = Counter()
    local = {}
    counts = defaultdict(Counter)
    best = []
    equal = 0
    for b in words(length)[0]:
        case_rows = rows(payload, "cases_"+b+".csv")
        more = rows(payload, "extra_"+b+".csv")
        free = rows(payload, "free_"+b+".csv")
        for main, additional, extended in zip(case_rows, more, free, strict=True):
            key = "_".join(main[t] for t in "bcdeh")
            if main["valid"] != "1":
                continue
            found["n"] += 1
            short = int(main["net"])
            tag = int(additional["net_F"])
            found["live_only"] += short > 0 >= tag
            found["fixed_only"] += tag > 0 >= short
            found["both_up"] += tag > 0 and short > 0
            found["neither"] += tag <= 0 and short <= 0
            found["harmed"] += any(int(main[p+"_"+part]) > 0
                                   for p in "CDE" for part in ("total", "worst", "late"))
            prefix = sum(int(extended["pre_"+p]) for p in "ABCDE")
            recurrent = sum(int(extended["cycle_"+p]) for p in "ABCDE")
            clean = all(main[p+"_slower"] == "0" for p in "ABCDE")
            # Decode the nominal and retained physical records independently.
            def price(letter):
                pad = (letter >> 6) % 2
                tail = [2 + sum(divmod((letter >> pos) % 4, 2)) for pos in (4, 2, 0)]
                return [2 + (letter >> 7) + 2*pad, 1 + pad, *tail]
            shifted = [price(code) for code in bytes.fromhex(main["K"])]
            regular = [price(code) for code in bytes.fromhex(main["R"])]
            safe = all(x <= y for a, z in zip(shifted[6:], regular[6:]) for x, y in zip(a, z))
            found["both_clean"] += clean and safe
            found["no_slow_job"] += clean
            found["period_up"] += recurrent > 0
            found["period_down"] += recurrent < 0
            found["clean_loss"] += clean and recurrent > 0
            found["clean_both_loss"] += clean and safe and recurrent > 0
            found["short_win_long_loss"] += short < 0 < recurrent
            found["prefix_win_long_loss"] += prefix < 0 < recurrent
            h = int(main["h"])
            observed = tuple((code // 128, time[0]) for code, time in
                             zip(bytes.fromhex(main["K"])[:h+1], shifted))
            require(local.setdefault(h, observed) == observed, (key, "view by phase"))
            if recurrent:
                counts[h][int(recurrent > 0)] += 1
                best.append((observed, int(recurrent > 0), key))
            else:
                equal += 1
    overview = next(r for r in rows(payload, "counts.csv") if r["scope"] == "all")
    require(int(overview["valid"]) == found["n"] and
            int(overview["harmed"]) == found["harmed"], "valid subset")
    for name, fields in [
        ("matched", "n live_only fixed_only both_up neither"),
        ("horizons", "n both_clean no_slow_job period_up period_down clean_loss "
                     "clean_both_loss short_win_long_loss prefix_win_long_loss")]:
        row = next(r for r in rows(payload, name+".csv") if r["scope"] == "valid")
        require(all(int(row[f]) == found[f] for f in fields.split()), name)
    bound = lower_bound(best, equal)
    total = 0
    for h, record in zip(sorted(counts), rows(payload, "longviews.csv"), strict=True):
        a, b = counts[h][0], counts[h][1]
        require(list(map(int, record.values())) == [h, a, b, min(a, b)], "recurrent votes")
        total += min(a, b)
    require(bound["minimum"] == total, "recurrent bound")
    return dict(valid=found["n"], conflicts=bound["conflicts"], minimum=total)
