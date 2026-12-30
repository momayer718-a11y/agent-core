"""Check reported counts, paired counterexamples and the post-hoc scale comparison."""

from collections import Counter

from reconstruct import reader, require


def values(row, fields):
    return tuple(int(row[k]) for k in fields.split())


def totals(rows, fields):
    return tuple(sum(int(r[k]) for r in rows) for k in fields.split())


def bill(rows, arm, ref, window, d=None):
    selected = {r["side"]: r for r in rows if r["arm"] == arm and r["ref"] == ref
                and r.get("window", r.get("part")) == window
                and (d is None or int(r["d"]) == d)}
    return tuple(int(selected[k]["change"]) for k in "abc")


def original(data, tag, n, useful, figures):
    audit = {r["rule"]: r for r in reader(data, tag+"_review")}
    check_fields = "moves jams congestion applied missed success"
    for rule, target in zip(("bar", "spring", "short"), figures, strict=True):
        row = audit[rule]
        require(values(row, "cases size possible") == (n, n*10, useful), tag)
        require(values(row, check_fields) == target, (tag, rule))
        suffix = "" if rule == "bar" else rule+"_"
        scan = list(reader(data, tag+"_"+suffix+"scores"))
        require(len(scan) == n and totals(scan, "moves jams applied missed success")
                == target[:2]+target[3:], (tag, rule, "rows"))
        require(int(row["harmful"]) == target[1]+target[2] > 0, "strong target")
    pairs = list(reader(data, tag+"_witness"))
    require(len(pairs) == n and totals(pairs, "good trapped dry") == (useful,)*3, tag)
    for r in pairs:
        require(int(r["good"]) == r["phase_mask"].count("1") == len(r["repeat"])-1
                and "-" not in r["repeat"], r["key"])
    if tag == "hold":
        summary = audit["spring"]
        require(values(summary, "old no_opportunity idle harmed improved edge change")
                == (9216, 12480, 11808, 672, 1344, 600, -8736), "spring review")
        count = Counter()
        for setting, result in zip(reader(data, "hold_settings"),
                                   reader(data, "hold_spring_scores"), strict=True):
            require(setting["key"] == result["key"], "spring order")
            count[setting["insert"]] += int(result["success"])
            if result["edge"] == result["old"] == "1" and result["label"] == "gain":
                count["open_end"] += 1
                require(not int(result["success"]), result["key"])
        require(count == dict(none=136, one=0, both=272, far=64, open_end=200), count)
        fees = list(reader(data, "hold_spring_bills"))
        require(bill(fees, "gear", "blank", "ridge") == (50688, -18432, 41472), "ridge")
        require(bill(fees, "live", "gear", "all") == (-8064, 4704, -5376), "new bill")
        require(bill(fees, "stick", "gear", "all") == (27048, -9072, 8232), "sticky")
        b, = (r for r in fees if r["arm"] == "live" and r["part"] == "all" and r["side"] == "b")
        require(values(b, "slower lost faster saved") == (1344, 7392, 1344, 2688), "b bill")


def offsets(cfg):
    n = int(cfg["n"])

    def near(value):
        p = int(value)
        target, shift = divmod(p+n//4, n//2)
        offset = shift-n//4
        require(abs(offset) <= 6, "matched offsets")
        return ("AB"[target % 2], offset)

    return cfg["height"], near(cfg["j"]), near(cfg["k"]), cfg["middle"]


def count_centers(tag, observed):
    """Post-hoc derivation from disjoint reach around A and B, not the policy."""
    slope = 5 if tag == "steep" else 3

    def reach(t):
        return 0 if t < 0 else 1+2*(t//slope)

    for a, b, counts in (
            (8, 9, {3: (112, 7, 0, 312, 120, 104), 5: (40, 3, 0, 112, 42, 30)}),
            (22, 24, {3: (0, 0, 0, 14, 0, 0), 5: (0, 0, 0, 4, 0, 0)}),
            (10, 11, {3: (70, 0, 0, 264, 88, 46), 5: (24, 0, 0, 98, 28, 14)})):
        expected = []
        for h in (24, 32):
            for middle in ("FG", "AG", "FB"):
                x = a+12*int("A" in middle)
                y = b+13*int("B" in middle)
                ab = reach(h-6-x)*reach(h-4-y)
                ba = reach(h-6-y)*reach(h-4-x)
                require(observed[a, b, h, middle] == ab+ba, (tag, a, b, h, middle))
                expected.append(ab+ba)
        require(tuple(expected) == counts[slope], (tag, a, b, expected))


def assembled(data, tag, n, counts, returns, outcomes, side_effects):
    def rows(table):
        return reader(data, tag+"_"+table)

    summaries = {int(r["d"]): r for r in rows("review")}
    success, needs, moves, jams, used1, used5, empty1, empty5 = outcomes
    for d, useful, empty in ((1, used1, empty1), (5, used5, empty5)):
        review = summaries[d]
        require(values(review, "n old local success needed") ==
                (n, n, success, success if d == 1 else 0, needs if d == 1 else 0), tag)
        require(values(review, "moves jams potential used harm no_opportunity") ==
                (moves, jams, useful, useful, moves-useful, empty), (tag, d))
        controls = {r["arm"]: r for r in rows("controls") if int(r["d"]) == d}
        require(values(controls["stops"], "jams harm") ==
                (0, moves-jams-useful), (tag, d, "limit"))
        require(all(int(controls[k]["hit"]) == 0 for k in ("no2", "no3", "fresh")), tag)
        require(values(controls["carry"], "hit repeat")+values(controls["wipe"], "hit repeat")
                == side_effects[:3]+(0,), tag)
    fields = "local jam return_after_debit return_after_decay double reversed"
    boundary = list(rows("boundary"))
    require(len(boundary) == n and totals(boundary, fields) == counts, (tag, "boundaries"))
    matched = {}
    pairs = Counter()
    observed = Counter()
    margins = [0, 0]
    for r, cfg, path in zip(boundary, rows("settings"), rows("live"), strict=True):
        key = cfg["key"]
        require(r["key"] == path["key"] == key, tag)
        require(r["opposite"] == r["assembled"] == r["local"], key)
        require(values(r, "missing boundary bypass") == (0, 0, 0), key)
        mode = path["mode"]
        require(mode[5:7] == r["primary"], key)
        for x, y, code in ((8, 9, mode[5]), (22, 24, mode[6]), (10, 11, r["skip"][1])):
            observed[x, y, int(cfg["height"]), cfg["middle"]] += int(code == "f")
        a, b = values(r, "a b")
        for t, (x, y, code) in enumerate(((22, 24, mode[6]), (10, 11, r["skip"][1]))):
            require((code == "f") == (a >= x and b >= y), (key, t))
            margins[t] += int(code == "f" and (a == x or b == y))
        if mode[5:7] == "fg":
            pairs[r["skip"][1]] += 1
        if mode[5] == "f" and tag != "steep":
            k = offsets(cfg)
            require(k not in matched, key)
            matched[k] = path
    require(tuple(pairs[x] for x in "fgj")+tuple(margins) == returns, (tag, pairs, margins))

    count_centers(tag, observed)
    specials = list(rows("secondary"))
    require(all(r["expected"] == r["measured"] == "1" for r in specials), tag)
    require(len(specials) == used5 and
            (sum(r["i"] == "7" for r in specials), sum(r["i"] == "8" for r in specials),
             sum(r["same_pins"] == "0" for r in specials),
             sum(r["same_energy"] == "0" for r in specials)) == side_effects[3:], tag)
    if tag == "wide":
        fees = list(rows("bills"))
        for d, charge, at, after in (
                (1, 110592, (-2518, 0, -2758), (-2634, 0, -2634)),
                (5, 55296, (-4348, 8355, -1246), (-4572, 8655, -1110))):
            require(bill(fees, "gear", "blank", "charge", d) == (charge, 0, charge), tag)
            for window, expected in (("before", (0,)*3), ("none", (0,)*3),
                                     ("at", at), ("after", after),
                                     ("all", tuple(x+y for x, y in zip(at, after)))):
                require(bill(fees, "live", "gear", window, d) == expected, (tag, d, window))
    return matched


def scale(small, wide):
    require(small.keys() == wide.keys() and len(small) == 655, "paired keys")
    changes = Counter()
    for k, a in small.items():
        b = wide[k]
        for pin in ("left", "right"):
            require(a[pin][6:8] == b[pin][6:8], (k, "AB clearance"))
        if any(a[pin][5] != b[pin][5] for pin in ("left", "right")):
            changes["contact"] += 1
        if a["mode"] != b["mode"]:
            changes[a["mode"][4]] += 1
            require(a["mode"][4] == a["mode"][9] and b["mode"] == "gggggfggggfg"
                    and {i for i, (u, v) in enumerate(zip(a["mode"], b["mode"])) if u != v}
                    == {4, 9}, (k, "changed jobs"))
    require(changes == dict(contact=576, f=95, j=13), changes)


def confirm(frozen):
    original(frozen, "dev", 2304, 712, [
        (1808, 384, 712, 712, 0, 126), (1424, 0, 712, 712, 0, 126),
        (1328, 0, 664, 664, 48, 118)])
    original(frozen, "hold", 13824, 2688, [
        (5376, 1344, 1344, 2688, 0, 472), (4032, 0, 1344, 2688, 0, 472),
        (3600, 0, 1200, 2400, 288, 420)])
    small = assembled(frozen, "small", 6144, (655, 92, 448, 187, 14, 278),
                      (448, 135, 52, 2, 84), (511, 383, 4126, 528, 3598, 34, 4456, 6110),
                      (1272, 1002, 424, 4, 30, 0, 0))
    wide = assembled(frozen, "wide", 13824, (655, 92, 448, 187, 14, 278),
                     (448, 135, 52, 2, 84), (619, 443, 3866, 430, 3436, 34, 12119, 13790),
                     (1272, 1002, 424, 4, 30, 0, 0))
    assembled(frozen, "steep", 13824, (227, 40, 156, 63, 4, 118),
              (156, 33, 30, 0, 26), (219, 156, 1242, 136, 1106, 20, 13265, 13804),
              (456, 366, 152, 2, 18, 11, 1))
    scale(small, wide)
    print("Checked reported counts, phase conflicts, consumption, side costs, reach counts and scale pairs.")
