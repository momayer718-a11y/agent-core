"""Post-freeze intersection of registered events on the same first single.

No choice or counterfactual is fed back. Only X and Y have deletion votes.
"""

from collections import Counter, defaultdict
import csv
from io import StringIO

from clockwork import check, clock, files, read, stream
from crosscheck import component


def local(program, i, route, trace):
    code = trace[i]
    state = int(bool(code & 8)), int(bool(code & 2))
    old = clock(route, program[i][0], 1, *state)[1]
    new = clock(route, program[i][0], 0, *state)[1]
    return new[0] < old[0] and new[1] <= old[1]


def next_case(program, trace, votes, at):
    cue = program[at][1]
    if program[at+1][2] or program[at+1][1] == cue or votes[at] & 7 == 7:
        return None
    for j in range(at+2, len(program)):
        if not program[j][2] and program[j][1] == cue:
            return j if trace[j] < 64 else None
    return None


def join(data, length):
    cases = defaultdict(Counter)
    witnesses = {}
    single = component(data, "single", length)
    paired = zip(files(data, "x"), files(data, "y"), strict=True)
    for x, y in paired:
        name, route = x["case"], x["route"]
        old = y["old"] == "1"
        program = None
        for policy, entry in (("X", x), ("Y", y)):
            key = route, policy
            stats = cases[key]
            stats.update(inputs=1, old=old)
            if entry["first"] == "":
                continue
            pulse = next(single)
            check((name, route, policy, entry["first"]) == tuple(list(pulse.values())[:4]),
                  "first pulse key")
            if not old:
                continue
            stats["first"] += 1
            if program is None:
                b, c, d, s, h = name.split("_")
                program = stream((b, c, d, int(s), int(h)))
            at = int(entry["first"])
            trace, advice = bytes.fromhex(entry[policy]), bytes.fromhex(entry["votes"])
            check(trace[at-1] >= 64 > trace[at] and trace[at+1] >= 64 and advice[at] & 1,
                  "strict single")
            j = next_case(program, trace, advice, at)
            if j is None:
                continue
            stats["reuse"] += 1
            good = local(program, at, route, trace) and local(program, j, route, trace)
            if not good:
                continue
            stats["both_now"] += 1
            if int(pulse["worse"]) >= 4:
                continue
            stats["upstream_clean"] += 1
            persistent = max(int(pulse[k]) for k in ("loopC", "loopD")) > 0
            stats["downstream_risk"] += persistent
            kind = "risk" if persistent else "other"
            witnesses.setdefault((*key, kind), (name, at, j))
    check(next(single, None) is None, "unmatched first")
    buf = StringIO()
    out = csv.writer(buf, lineterminator="\n")
    fields = "inputs old first reuse both_now upstream_clean downstream_risk".split()
    out.writerow(["route", "model", *fields, "first_risk", "first_other"])
    for key, stats in sorted(cases.items()):
        counts = [stats[name] for name in fields]
        check(counts == sorted(counts, reverse=True), "nested cohorts")
        refs = [".".join(map(str, witnesses.get((*key, kind), ())))
                for kind in ("risk", "other")]
        out.writerow([*key, *counts, *refs])
    return buf.getvalue().encode("ascii")


def rhythms(data, length):
    """Descriptive conditioning selected after reading both batches."""
    target = {3: {("011", "100"), ("101", "010"), ("110", "001")},
              4: {("1111", "0000")}}[length]
    groups = defaultdict(Counter)
    cut = 6+10*length
    last = None
    calendars = {}
    for x, y, z in zip(files(data, "x"), files(data, "y"), files(data, "z"), strict=True):
        case, route = y["case"], y["route"]
        check(x["case"] == z["case"] == case and x["route"] == z["route"] == route, case)
        b, c, d, s, h = case.split("_")
        if last != b:
            last = b
            calendars = {}
            for record in read(data, "fixed_"+b+".csv"):
                index = (record["c"], record["d"], record["h"], record["route"], record["n"])
                good = int(record["nowA"]) < 0 and int(record["nowB"]) <= 0
                harm = max(int(record["loopC"]), int(record["loopD"])) > 0
                calendars[index] = good, harm, int(record["loopD"])
            first = {(row["case"], row["route"]): row
                     for row in read(data, "single_"+b+".csv") if row["model"] == "Y"}
        subset = b+"_"+c if (b, c) in target else "other"
        scopes = ["all", "old"] if y["old"] == "1" else ["all"]
        counter = Counter(inputs=1, first_x=bool(x["first"]), first_y=bool(y["first"]),
                          first_z=bool(z["first"]))
        if y["first"]:
            pulse = first[case, route]
            check(y["first"] == pulse["n"], "Y first index")
            if max(int(pulse["loopC"]), int(pulse["loopD"])) > 0:
                ok, risk, change = calendars[c, d, h, route, y["first"]]
                counter.update(first_y_risk=1, same_job_K_risk=risk,
                               same_job_K_ok=ok, same_job_K_D_down=change < 0)
        for n, (a, v, w) in enumerate(zip(bytes.fromhex(y["XK"]), bytes.fromhex(y["YK"]),
                                          z["shadow"], strict=True), cut):
            if n % 5 == int(h):
                continue
            check(bool(a & 1) == (w != "0"), "base decision")
            good, risky, _ = calendars[c, d, h, route, str(n)]
            if not (a & 1 and good):
                continue
            group = "risk" if risky else "other"
            counter[group] += 1
            counter["Y_block_"+group] += not (v & 1)
            counter["Z_block_"+group] += w == "2"
        for scope in scopes:
            groups[route, scope, subset].update(counter)
    fields = ("inputs first_x first_y first_z first_y_risk same_job_K_risk same_job_K_ok "
              "same_job_K_D_down risk other Y_block_risk Y_block_other "
              "Z_block_risk Z_block_other").split()
    buf = StringIO()
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(["route", "scope", "rhythm", *fields])
    for key, row in sorted(groups.items()):
        out.writerow([*key, *(row[f] for f in fields)])
    for version, filename in (("Y", "filter.csv"), ("Z", "z_screen.csv")):
        for base in read(data, filename):
            by_group = [row for key, row in groups.items()
                        if key[:2] == (base["route"], base["scope"])]
            for column, original in (("risk", "risk"), ("other", "safe"),
                                     (version+"_block_risk", "reject_risk"),
                                     (version+"_block_other", "reject_safe")):
                check(sum(row[column] for row in by_group) == int(base[original]), original)
    return buf.getvalue().encode("ascii")
