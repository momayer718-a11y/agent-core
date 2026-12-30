"""Independently check the marker study using eight patterns and mirror pairs."""

from collections import Counter, defaultdict
from itertools import islice, product

from audit_motion import dates, digest, digit, eq, exact, gate_result, occupancy, rows, serial


DEVICES = ("plain", "middle", "dial")


def summary(word, mode):
    """Given the total, the dial identifies the sole occupied or unoccupied slot."""
    n = word.count("1")
    tag = 0
    if mode == "middle":
        tag = int(word[1] == "1")
    elif mode == "dial":
        if n == 1:
            tag = word.index("1")
        if n == 2:
            tag = -word.index("0") % 3
    return "0123456789ab"[3*n+tag]


def verify_shapes():
    words = ["".join(c) for c in product(".fhuv", repeat=7) if c.count("f") <= 1]
    words.sort(key=lambda s: (s.find("f"), s.replace("f", "")))
    eq(len(words), 45056, "seven-tick families")
    checked = []
    source = zip(words, rows("marker_work"), rows("marker_packets"), strict=True)
    for j, (word, actual, packet) in enumerate(source):
        x, y = serial(word, 0), serial(word, 1)
        effects = {q: "".join(map(str, gate_result(x, y, q.upper())[3])) for q in "xy"}
        job = dict(row=j, word=word, x=dates(x), y=dates(y), effect_x=effects["x"], effect_y=effects["y"])
        exact(actual, job, "cart trial")
        queries = "".join("0" if a == "." else "1" for a in word)
        signals = dict(row=j, requests=queries, x=occupancy(x, 7), y=occupancy(y, 7))
        for q in "xy":
            signals["tags_"+q] = "".join(summary(signals[q][i:i+3], mode)
                                         for i in (0, 3) for mode in DEVICES)
        exact(packet, signals, "cart readings")
        checked.append((job, signals))
    return checked


def check_journals(trials):
    log = rows("marker_log")
    count = 0
    for device, gate, names in product(DEVICES, "xy", ("xy", "yx")):
        actions = rows(f"marker_{gate}_{names}")
        for start in range(0, len(trials), 384):
            part = trials[start:start+384]
            batch = []
            for (_, data), action in zip(part, islice(actions, len(part)), strict=True):
                triplets = []
                for tick in range(7):
                    reading = "--"
                    if tick in (2, 5):
                        reading = "".join(summary(data[q][tick-2:tick+1], device) for q in names)
                    triplets.append((action[device][tick], data["requests"][tick], data[gate][tick]+reading))
                batch.append(triplets)
            exact(next(log), dict(device=device, source=gate, names=names, start=start, size=len(part),
                                  digest=digest(batch)), "marker PQR")
            count += 1
        eq(next(actions, None), None, "additional decisions")
    eq((next(log, None), count), (None, 1416), "marker log count")
    print("independent marker journals", count, flush=True)


def score_one(c, choices, side, t, eligible, jobs, errors, same_budget):
    stops = set(i for i, marker in enumerate(choices) if marker.isupper()) & jobs
    proper = jobs - errors
    c.update(runs=1, jobs=len(jobs), wrong=len(errors), correct=len(proper), clean=int(not errors),
             saved=len(stops & errors), left=len(errors - stops), keep=len(proper - stops),
             false_stop=len(proper & stops), clean_stop=len(stops) if not errors else 0,
             ever=int(choices != "."*7))
    if t is None:
        return
    chosen = choices[t].lower()
    c.update(error_runs=1, eligible=int(eligible), not_ready=int(not eligible),
             stop_first=int(t in stops))
    if chosen == ".":
        c.update(undecided=1, erased=int(eligible))
    else:
        first = choices.lower().find(chosen)
        c.update(right=int(chosen == side), wrong_line=int(chosen != side), premature=int(not eligible),
                 spare=int(t > first), lead_sum=t-first, uniform2=1, recent2=same_budget[0],
                 most2=same_budget[1])


def control(groups, source):
    """Compare the whole-cart counts available at T. A tie earns one half."""
    latest = []
    many = []
    for q in range(2):
        values = [g[q].count("1") for g in groups]
        latest.append(max((t for t, n in enumerate(values) if n), default=-1))
        many.append(sum(values))
    side = "xy".index(source)
    return [1 if x[0] == x[1] else 2 * int(x[side] == max(x)) for x in (latest, many)]


def check_trials(trials):
    stats = defaultdict(Counter)
    exposure = defaultdict(Counter)
    for gate in "xy":
        records = zip(trials, rows("marker_" + gate + "_xy"), rows("marker_" + gate + "_yx"),
                      rows("marker_clock_" + gate), strict=True)
        for j, ((job, data), base, inverse, observed) in enumerate(records):
            group = "light" if "f" in job["word"] else "base"
            starts = {t for t, bit in enumerate(data["requests"]) if bit == "1"}
            errors = {t for t in starts if int(job[gate][t], 16)-t >= 3}
            t = min(errors, default=None)
            buckets = [(data["x"][s:s+3], data["y"][s:s+3]) for s in (0, 3)]
            closed = [] if t is None else buckets[:t//3]
            eligible = any(u != v for u, v in closed)
            budget = control(closed, gate)
            if t is not None:
                exposure[group][tuple(closed)] += 2
            timeline = dict(row=j, T=digit(t), eligible=int(eligible) if errors else "-")
            pressure = [data["requests"][:a].count("1") - data[gate][:a].count("1") for a in range(7)]
            eq((base["row"], inverse["row"]), (str(j), str(j)), "marker row")
            for device in DEVICES:
                # At the first separating cart the other source is excluded forever.
                first = min((3*i+3 for i, (u, v) in enumerate(buckets)
                             if summary(u, device) != summary(v, device)), default=None)
                timeline[device] = digit(first)
                for names, submitted in (("xy", base), ("yx", inverse)):
                    side = "ab"[names.index(gate)]
                    wanted = "".join("." if first is None or i < first else
                                     (side.upper() if pressure[i] >= 2 else side) for i in range(7))
                    eq(submitted[device], wanted, (j, names, device))
                    score_one(stats[group, device], wanted, side, t, eligible, starts, errors, budget)
            exact(observed, timeline, "decision time")
    for item in rows("marker_scores"):
        c = stats.pop((item.pop("cohort"), item.pop("device")))
        exact(item, c, "marker score")
    eq(len(stats), 0, "missing panel")
    return exposure


def codes(exposure, trials):
    published = list(rows("marker_codes"))
    result = {(r["cohort"], r["code"]): r for r in published}
    eq((len(published), len(result)), (128, 128), "unique cohort and encoding")
    witness = {r["code"]: r for r in rows("witnesses")}
    eq(len(witness), 64, "opposite-source witnesses")
    for cohort in ("base", "light"):
        for bits in product("01", repeat=6):
            encoding = "".join(bits)
            tags = {f"{i:03b}": (i.bit_count(), label) for i, label in enumerate(("0", *bits, "0"))}
            visible = hidden = 0
            for pairs, n in exposure[cohort].items():
                if all(x == y for x, y in pairs):
                    continue
                if all(tags[x] == tags[y] for x, y in pairs):
                    hidden += n
                else:
                    visible += n
            exact(result.pop((cohort, encoding)), dict(cohort=cohort, code=encoding,
                  eligible=visible+hidden, split=visible, missed=hidden), "binary alphabet")
            if cohort == "light":
                pair = witness[encoding]
                a, b = (trials[int(pair[key])] for key in ("via_x", "via_y"))
                eq(a[0]["word"].count("f"), 1, "light shape")
                eq(b[0]["word"], a[0]["word"].translate(str.maketrans("uv", "vu")), "opposite word")
                eq((a[1]["requests"], a[0]["x"]), (b[1]["requests"], b[0]["y"]), "same result")
                eq(pair["outside"], a[0]["x"], "witness order")
                eq((a[0]["effect_x"][5], b[0]["effect_y"][5]), ("1", "2"), "opposite causes")
                eq((pair["first_x"], pair["first_y"]), (a[1]["x"][:3], a[1]["y"][:3]), "order")
                eq(str(tags[pair["first_x"]][1]), pair["same_bit"], "collision")
                first = min(i for i, d in enumerate(a[0]["x"]) if d != "-" and int(d, 16) > i+2)
                eq((first, pair["T"]), (5, "5"), "witness T")
                for q in "xy":
                    a_full = occupancy([int(d, 16) for d in a[0][q] if d != "-"], 15)
                    b_full = occupancy([int(d, 16) for d in b[0][q] if d != "-"], 15)
                    for offset in range(0, 15, 3):
                        eq(tags[a_full[offset:offset+3]], tags[b_full[offset:offset+3]], "same tag")
    eq(len(result), 0, "extra encoding")


def check():
    trials = verify_shapes()
    check_journals(trials)
    exposure = check_trials(trials)
    codes(exposure, trials)
    print("independent cart decisions", len(trials) * 4, "encodings", 128, "opposite pairs", 64,
          flush=True)


if __name__ == "__main__":
    check()
