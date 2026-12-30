"""Audit the matched-triple veto by indexing completed ordinary triples."""

from collections import Counter, defaultdict
from pathlib import Path

from clockwork import check, clock, files, ordered, projected, read, stream
from crosscheck import Independent, physical


def reproduce(program, route, shared):
    records = []
    references, codes, opinions = bytearray(), bytearray(), []
    ordinary = defaultdict(list)
    front, exit_delay, actions, tails = [], [], [], []
    default, tail = 0, (0, 0)
    for n, (day, uv, short) in enumerate(program):
        subset = records[-6:]
        fit = projected(tuple((pair, good) for pair, good, warning in subset), uv)
        wants = default == 1 and fit % 2 == 1 and not short
        veto = False
        if wants:
            for pair, _, warning in subset:
                if warning:
                    shared_empty = fit & 8
                    left = fit & 16 and pair[0] == uv[0]
                    right = fit & 32 and pair[1] == uv[1]
                    both = fit & 64 and uv == pair
                    if shared_empty or left or right or both:
                        veto = True
        opinions.append("2" if veto else "1" if wants else "0")
        actions.append(0 if wants and not shared and not veto else default)
        tails.append(tail)
        code, _, tail, service, delay = clock(route, day, actions[-1], *tail)
        front.append(service)
        exit_delay.append(delay)
        codes.append(code)
        if service == 3:
            default = 1
        # The evidence file records insertions actually available at a decision.
        if n < 2 or n+1 == len(program):
            continue
        j = n-2
        triple = tuple((program[i][1], actions[i]) for i in range(j, n+1))
        if not any(day[2] for day in program[j:n+1]):
            ordinary[triple].append(n)
        if program[j][2] and actions[j] == 1:
            choices = [end for end in ordinary[triple] if end < j]
            warning = bool(choices) and exit_delay[choices[-1]] != delay
            references.append(choices[-1]-1+128*warning if choices else 0)
            records.append((program[j][1], front[j] == 1, warning))
    return codes.hex(), references.hex(), "".join(opinions), tails


def check_z(payload, length):
    start = 6+10*length
    singles = iter(read(payload, "z_pulses.csv"))
    rows = files(payload, "z")
    seen = Counter()
    summary = defaultdict(Counter)
    prior = None
    for (key, route), record, info in zip(ordered(length), rows, files(payload, "y"), strict=True):
        name = "_".join(map(str, key))
        check(record["case"] == name and record["route"] == route, name)
        if key[:3] != prior:
            prior = key[:3]
            cache = {}
        calendar = stream(key)
        if (key[-1], route) not in cache:
            cache[key[-1], route] = Independent(calendar, route, start)
        engine = cache[key[-1], route]
        z, r, own, tails = reproduce(calendar, route, False)
        _, refs, fixed, other = reproduce(calendar, route, True)
        check([z, r, refs, own[start:], fixed[start:]] == list(record.values())[2:7], "triple audit")
        observed = [i for i in range(start+1, len(own)-1)
                    if own[i] == "1" and own[i-1] != "1" and own[i+1] != "1"]
        check([str(len(observed)), str(observed[0]) if observed else ""] ==
              [record["strict"], record["first"]], "first exception")
        if observed:
            i = observed[0]
            proof = engine.compare(i, tails[i])
            physical(name, i, route, proof, next(singles), (name, route, i))
            seen["selected"] += 1
        for n in range(start, len(own)):
            if fixed[n] == "0":
                continue
            proof = engine.compare(n, other[n])
            if proof[0] >= 0 or proof[1] > 0:
                continue
            danger = max(proof[-2:]) > 0
            for scope in (("all", "old") if info["old"] == "1" else ("all",)):
                stats = summary[route, scope]
                stats["risk" if danger else "safe"] += 1
                if fixed[n] == "2":
                    stats["reject_risk" if danger else "reject_safe"] += 1
                elif proof[9] < 4 and danger:
                    stats["remaining_hidden"] += 1
        seen["rows"] += 1
    check(next(singles, None) is None, "trailing matched rows")
    for row in read(payload, "z_screen.csv"):
        stats = summary[row["route"], row["scope"]]
        check(all(stats[field] == int(row[field]) for field in
                  ("risk", "safe", "reject_risk", "reject_safe", "remaining_hidden")), "Z screen")
    return dict(seen)


if __name__ == "__main__":
    data = {p.name[4:]: p.read_bytes() for p in Path(".").glob("dev_*")}
    print(check_z(data, 3))
