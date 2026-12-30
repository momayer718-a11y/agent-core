"""Score three recorded instruments and separately enumerate 64 static encodings."""

from collections import Counter, defaultdict
from itertools import product
import json
from pathlib import Path

from cartshop import DEVICES
from records import table, read


def jobs(case, gate, threshold):
    requested = [i for i, ch in enumerate(case["word"]) if ch != "."]
    wrong = [i for i in requested if int(case[gate][i], 16) > i + threshold]
    return requested, wrong


def patterns(packet, t):
    return tuple((packet["x"][s:s+3], packet["y"][s:s+3]) for s in range(0, t-2, 3))


def compare(groups, gate):
    totals = [0, 0]
    recent = [-1, -1]
    for j, row in enumerate(groups):
        for k, pattern in enumerate(row):
            total = pattern.count("1")
            totals[k] += total
            if total:
                recent[k] = j
    chosen = "xy".index(gate)

    def points(data):
        a, b = data[chosen], data[1-chosen]
        return 1 if a == b else 2 * int(a > b)

    return points(recent), points(totals)


def distinct(a, b, index):
    if a.count("1") != b.count("1"):
        return True
    if a == b:
        return False
    left = index >> (int(a, 2) - 1)
    right = index >> (int(b, 2) - 1)
    return bool((left ^ right) & 1)


def evaluate(data):
    limit = json.loads(Path("frozen.json").read_bytes())["cart"]["deadline"]
    results = {}
    stats = defaultdict(Counter)
    families = defaultdict(Counter)
    for gate, names in product("xy", ("xy", "yx")):
        sources = [read(data["marker_" + suffix + ".csv"])
                   for suffix in ("work", "packets", gate + "_" + names)]
        clocks = []
        for i, (item, packet, pre) in enumerate(zip(*sources, strict=True)):
            if not all(r["row"] == str(i) for r in (item, packet, pre)):
                raise ValueError("misaligned readings")
            cohort = "light" if "f" in item["word"] else "base"
            starts, errors = jobs(item, gate, limit)
            t = errors[0] if errors else None
            route = None
            eligible = False
            if errors:
                effect = int(item["effect_" + gate][t])
                if effect not in (1, 2):
                    raise ValueError("not a single physical source")
                route = "ab"[names.index("xy"[effect-1])]
                groups = patterns(packet, t)
                eligible = any(a != b for a, b in groups)
                families[cohort][groups] += 1
                recent, most = compare(groups, gate)
            clock = dict(row=i, T=t if errors else "-", eligible=int(eligible) if errors else "-")
            for device in DEVICES:
                seq = pre[device]
                onset = next((j for j, code in enumerate(seq) if code.isalpha()), None)
                clock[device] = onset if onset is not None else "-"
                c = stats[cohort, device]
                c["runs"] += 1
                c["jobs"] += len(starts)
                c["clean"] += int(not errors)
                c["wrong"] += len(errors)
                c["correct"] += len(starts) - len(errors)
                c["ever"] += int(onset is not None)
                saved = sum(seq[j].isupper() for j in errors)
                false = sum(seq[j].isupper() for j in starts) - saved
                c["saved"] += saved
                c["false_stop"] += false
                c["left"] += len(errors) - saved
                c["keep"] += len(starts) - len(errors) - false
                c["clean_stop"] += false if not errors else 0
                if not errors:
                    continue
                c["error_runs"] += 1
                c["eligible"] += int(eligible)
                c["not_ready"] += int(not eligible)
                c["stop_first"] += int(seq[t].isupper())
                if seq[t].isalpha():
                    good = seq[t].lower() == route
                    c["right"] += int(good)
                    c["wrong_line"] += int(not good)
                    c["premature"] += int(not eligible)
                    c["spare"] += int(good and onset < t)
                    c["lead_sum"] += t - onset if good else 0
                    c["uniform2"] += 1
                    c["recent2"] += recent
                    c["most2"] += most
                else:
                    c["undecided"] += 1
                    c["erased"] += int(eligible)
            if names == "xy":
                clocks.append(clock)
        if names == "xy":
            results["marker_clock_" + gate + ".csv"] = table(clocks)
    fields = ("runs jobs clean wrong correct error_runs eligible not_ready ever right wrong_line "
              "undecided erased premature spare lead_sum uniform2 recent2 most2 stop_first "
              "saved false_stop keep left clean_stop").split()
    results["marker_scores.csv"] = table(
        dict(cohort=k, device=d, **{name: c[name] for name in fields})
        for (k, d), c in sorted(stats.items()))
    codes = []
    for cohort, counts in sorted(families.items()):
        eligible = sum(n for pairs, n in counts.items() if any(a != b for a, b in pairs))
        for index in range(64):
            split = sum(n for pairs, n in counts.items() if any(distinct(a, b, index) for a, b in pairs))
            code = "".join(str((index >> j) & 1) for j in range(6))
            codes.append(dict(cohort=cohort, code=code, eligible=eligible, split=split,
                              missed=eligible-split))
    results["marker_codes.csv"] = table(codes)
    return results
