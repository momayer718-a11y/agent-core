"""Tie headline statements to individual outcomes, including counterexamples."""

from collections import Counter

from calendar_check import read, require


def rows(data, name):
    for r in read(data, name):
        yield {k: int(v) if v.lstrip("-").isdigit() else v for k, v in r.items()}


def totals(records, *keys):
    return tuple(sum(r[k] for r in records) for k in keys)


def net(bills, subject, reference, column="net"):
    values = [r for r in bills if r["window"] == "all" and
              (r["arm"], r["ref"]) == (subject, reference)]
    return tuple(sum(r[column] for r in values if r["away"] == where and r["side"] == s)
                 for where in (0, 1) for s in "ab")


def initial(data, key, dev):
    def table(t):
        return list(rows(data, key+"_"+t))
    review = {r["rule"]: r for r in table("review")}
    n, exact, diff, original, chosen = ((1152, 384, 208, 192, 128) if dev else
                                         (4608, 1152, 792, 576, 432))
    expect = {"base": (original, original), "guard": (chosen, 0), "constant": (0, 0),
              "proxy": (96, 160) if dev else (288, 576)}
    require(review.keys() == expect.keys(), "missing rules")
    for rule, (wins, errors) in expect.items():
        r = review[rule]
        require(all(r[k] == n for k in ("n", "habit", "passive", "need", "free")), "admission")
        require((r["no_lead"], r["exact"], r["read_diff"]) == (exact, exact, diff), "census")
        require((r["success"], r["wrong"], r["hidden_wrong"], r["back"]) ==
                (wins, errors, errors, errors), "outcomes")
    material = {r["pair"]: r for r in table("bounds")}
    settings = {r["key"]: r for r in table("settings")}
    require(len(settings) == len(material) == n, "pair count")
    require(sum(x["same"] for x in material.values()) == (944 if dev else 3816), "identical")
    for mode in ("", "guard_"):
        changes = Counter()
        for r in table(mode+"pairs"):
            p = settings[r["pair"]]
            t = p["event"]
            exact_strike = p["lead"] == p["load"]+1
            informative = p["tail"] >= 1+p["extra"]
            expected = exact_strike and informative and (not mode or not p["extra"])
            require((r["success"], r["wrong"]) ==
                    (int(expected), int(not mode and exact_strike and not informative)),
                    ("initial prediction", p["key"]))
            if mode:
                cert = material[p["key"]]
                require((not cert["count_deadline"]) == expected == (not cert["count_end"]),
                        "opportunity mismatch")
            if r["success"]:
                changes["stop", r["away_stop"]-t] += 1
                require(r["choice"] == r["visible"] == r["away_stop"], "selection timing")
                require(r["physical"] == t+1, "early physical difference")
                for where in ("stay", "away"):
                    require(all(r[where+"_"+k] != "" for k in ("body", "message")), "exchange")
                    require(r[where+"_other"] == "", "partner intervention")
                require(r["away_hide"] != "" and r["stay_cool"] != "", "removal")
            if r["wrong"]:
                changes["back", r["stay_back"]-t] += 1
                require(r["stay_stop"] < r["visible"], "visible too soon")
        if not mode:
            expected = ({("stop", 2): 192, ("back", 4): 192} if dev else
                        {("stop", 2): 336, ("stop", 3): 240, ("back", 4): 240,
                         ("back", 5): 144, ("back", 6): 192})
        else:
            expected = {("stop", 2): 128} if dev else {("stop", 2): 288, ("stop", 3): 144}
        require(changes == expected, "switch distribution")
    base, guarded = table("bills"), table("guard_bills")
    require(net(base, "keep", "plain") == net(guarded, "keep", "plain") ==
            ((-448, -576, -32, -96) if dev else (-1872, -2880, -288, -768)), "early cost")
    require(net(base, "usual", "keep") == ((-128, -384, 2304, 0) if dev
            else (-768, -1344, 6336, 0)), "base cost")
    require(net(guarded, "usual", "keep") == (0, 0, 768 if dev else 2448, 0), "guard cost")
    require(net(guarded, "usual", "keep", "slower") == (0, 0, 0, 0), "slower job")
    print(key, n, "paired schedules,", chosen, "zero-error withdrawals", flush=True)


def material(data, lag):
    key = "wear"+str(lag)
    def table(t):
        return list(rows(data, key+"_"+t))
    review = table("review")
    require(not sum(r["prediction_miss"] for r in review), "wear prediction")
    scores = [r for r in table("scores") if r["arm"] == "guard"]
    require(len(scores) == 960 and totals(scores, "success", "retired", "wrong") ==
            (86, 128, 42), "guard census")
    require(totals([r for r in review if r["arm"] == "base"], "success", "wrong") ==
            (240, 240), "baseline")
    require(all(r["n"] == r["habit"] == r["passive"] == r["need"] == r["free"]
                and r["n"] == 4*r["no_lead"] for r in review), "all retained")
    for r in review:
        if r["arm"] in ("hide2", "hide10", "both", "cool1"):
            require(r["retired"] == r["wrong"] == 0, "joint benefit and cost")
        if r["arm"] == "hide7":
            require(r["changed_stay"] == r["changed_away"] == 0, "irrelevant record")
    keep = {r["key"]: r for r in table("settings")}
    path = {(r["pair"], r["away"]): (r["wait_a"], r["work_a"])
            for r in table("paths") if r["arm"] == "keep"}
    require(len(keep) == 960 and len(path) == 1920, "incomplete paths")
    counts = Counter()
    schedule = {}
    for t in scores:
        r = keep[t["pair"]]
        v, w = r["old"], r["new"]
        name = r["key"]
        # Direct construction, independent of the search in the two bound calculations.
        other = name[0]+str(int(name[1:])-w).zfill(4)
        require(keep[other] == (r | {"key": other, "new": 0}), "wrong material twin")
        require(path[name, 1] == path[other, 0], "distinguishable local record")
        if t["retired"]:
            at = 12 if lag and r["extra"] == 2 else 11
            require(t["away_stop"] == at, "arrival equality")
            counts[at, t["wrong"]] += 1
        if t["wrong"]:
            require(w < v and t["stay_stop"] == t["away_stop"] and
                    t["stay_back"] == t["visible"] == t["stay_stop"]+2,
                    "mistake or recovery")
        schedule[r["site"], r["q"], v, w, r["lead"], r["load"], r["extra"]] = t
    require(counts == ({(11, 0): 84, (11, 1): 36, (12, 0): 2, (12, 1): 6} if lag else
                       {(11, 0): 86, (11, 1): 42}), "switch and return")
    for q, swaps in ((1, (8, 6, 8, 2)), (2, (6, 12, 10, 4))):
        pairs = [(r, schedule[7, *index[1:]]) for index, r in schedule.items()
                 if index[:2] == (2, q)]
        observed = tuple(sum(x[k]-y[k] == sign for x, y in pairs)
                         for k in ("success", "wrong") for sign in (1, -1))
        require(len(pairs) == 192 and observed == swaps, "location changes")
    bounds = {r["family"]: tuple(r[k] for k in ("n", "matched", "clear_match", "open",
                                                 "success", "wrong", "mismatch"))
              for r in table("ceiling")}
    require(bounds == {"fixed": (240, 208, 208, 32, 32, 0, 0),
                       "durable": (600, 546, 546, 54, 54, 0, 0),
                       "any": (960, 960, 960, 0, 86, 42, 86)}, "material bounds")
    bills = table("bills")
    require(net(bills, "keep", "plain") == (-480, -480, 0, 0), "arrival costs")
    require(net(bills, "guard", "keep") == (-20, -84, 760 if lag else 768, 0),
            "policy costs")
    timing = [r | {"window": "all", "ref": "seven"} for r in table("timing")]
    require(net(timing, "keep", "seven") == (288, 0, 288, 0) and
            net(timing, "guard", "seven") == (268, -24, 328 if lag else 336, 0),
            "repositioning costs")
    print(key, "960 opposite full histories, 86 successes and 42 mistaken stops", flush=True)
    return [(r["pair"][1:], r["success"], r["wrong"], r["retired"]) for r in scores]


def confirm(data):
    initial(data, "dev", True)
    initial(data, "hold", False)
    require(material(data, 0) == material(data, 15), "different success by receipt delay")
