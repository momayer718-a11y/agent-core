"""Two physical stages. The only feedback in carry is completed residence time."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path

from earlier import compare, metrics

HERE = Path(__file__).resolve().parent
SIZES = {"dev": (3, 3), "hold": (6, 7)}
FLOWS = ("coupled", "early", "short", "rotate")
MODES = ("carry", "keep", "now")


def project(bits, flow):
    arriving = bits if flow != "short" else (0,) * len(bits)
    light = (
        (0,) * len(bits)
        if flow == "early"
        else bits[-1:] + bits[:-1]
        if flow == "rotate"
        else bits
    )
    return [0] * 8 + list(arriving) + [0], [0] * 8 + list(light) + [0]


def cycle(a, b, size, w):
    u = a + w
    if u < b:
        start = u
        other = max(b, u + size)
    else:
        other = b + 2 * (u == b)
        start = max(u, other + 2)
    return [[a, w, u, start, start + size], [b, 0, b, other, other + 2]]


def charge(elapsed):
    return 2 * min(1, max(0, elapsed // 2 - 1))


def play(earlier, light, t, moved, mode):
    w = 0
    out = []
    for i, (e, x) in enumerate(zip(earlier, light, strict=True)):
        clock = 12 * (1 + i)
        a, b = clock - e, clock + 5 * int(i < 3 or (i >= t and moved))
        line = cycle(a, b, 2 - x, w)
        out.append(line)
        elapsed = line[0][-1] - a
        if mode == "carry":
            w = charge(elapsed)
        elif mode == "keep":
            w = max(w, charge(elapsed))
    return out


def upstream(rows):
    job = [r[0][4] - (12 * (i + 1) - 2) for i, r in enumerate(rows)]
    return sum(job), max(job), sum(z > 6 for z in job)


def differences(old, new):
    delta = compare(old, new)
    for k, a, v in zip(
        ("work", "worst", "late"), upstream(old), upstream(new), strict=True
    ):
        delta["source_" + k] = v
        delta["source_saved_" + k] = a - v
    return delta


def why_failed(pair, base, index, qualified):
    if not qualified:
        return "ineligible"
    if index is None:
        return "no_opportunity"
    loc = index
    if any(a[: loc + 1] != b[: loc + 1] for a, b in zip(pair, base, strict=True)):
        return "changed_before"
    a, b = pair
    if [v[0] for v in a[:loc]] != [v[0] for v in b[:loc]] or a[loc][0][:3] != b[loc][0][
        :3
    ]:
        return "other_history"
    spans = [r[loc][0][-1] - r[loc][0][0] for r in pair]
    if spans[0] == spans[1]:
        return "same"
    choices = [r[loc + 1][0][1] for r in pair]
    assert [charge(x) for x in spans] == choices
    if choices != [2, 0]:
        return "same_action"
    if [charge(x) for x in spans[::-1]] != [0, 2] or [
        job[loc][0][1] for job in pair
    ] != [2, 2]:
        return "unused"
    if a != base[0] or any(r[0][1] for r in b[loc + 1 :]):
        return "unstable"
    diff = differences(base[1], b)
    if (
        diff["harmed"]
        or diff["a_slower"]
        or diff["b_slower"]
        or diff["later_end"]
        or diff["a_saved_time"] <= 0
    ):
        return "harm"
    if (
        diff["source_saved_work"] != diff["a_saved_time"]
        or min(diff["source_saved_worst"], diff["source_saved_late"]) < 0
    ):
        return "upstream_harm"
    if max(impact(pair, loc, 0)) > 0:
        return "material_cost"
    return "passed"


def impact(pair, i, light):
    change = []
    for log in pair:
        job = log[i]
        nominal = cycle(12 * (i + 1), job[1][0], 2 - light, job[0][1])
        change.extend(
            x[4] - x[0] - (y[4] - y[0]) for x, y in zip(job, nominal, strict=True)
        )
    return change


def report(sample, flow):
    p, q = SIZES[sample]
    boundary = 8 + p
    rec = Counter(
        {
            k: 0
            for k in (
                "days",
                "eligible",
                "passed",
                "ineligible",
                "early_alone_free",
                "false_stop",
                "eligible_false_stop",
                "loss",
                "eligible_loss",
            )
        }
    )
    billing = {}
    examples = {}
    trace = sha256()
    for bits in product((0, 1), repeat=p + q):
        early, light = project(bits, flow)
        sets = {
            r: [play(early, light, boundary, m, r) for m in (False, True)]
            for r in MODES
        }
        pair, keep, direct = sets.values()
        assert pair[0][:boundary] == pair[1][:boundary]
        tail = slice(boundary - 4, boundary)
        ready = bool(
            compare(direct[0][tail], keep[0][tail])["joint"]
            and all(t[0][1] for t in keep[0][tail])
        )
        rec["days"] += 1
        rec["eligible"] += ready
        dropped = any(not v[0][1] for v in pair[0][4:])
        rec["false_stop"] += dropped
        rec["eligible_false_stop"] += dropped and ready
        for r, runs in sets.items():
            for side, log in enumerate(runs):
                trace.update(json.dumps(log, separators=(",", ":")).encode())
                delta = differences(keep[side], log)
                billing.setdefault(
                    ("gone_" if side else "stay_") + r, Counter()
                ).update(delta)
                if r == "carry":
                    if ready:
                        billing.setdefault(
                            "eligible_gone" if side else "eligible_stay", Counter()
                        ).update(delta)
                    if not side:
                        hurt = bool(delta["a_slower"] + delta["b_slower"])
                        rec["loss"] += hurt
                        rec["eligible_loss"] += ready and hurt
                        if hurt and "loss" not in examples:
                            z = next(
                                i
                                for i, row in enumerate(log)
                                if not row[0][1] and i >= 4
                            )
                            examples["loss"] = dict(
                                bits=bits,
                                at=z + 1,
                                actual=log[z - 1 : z + 1],
                                held=keep[0][z - 1 : z + 1],
                            )
        i = boundary + bits[p:].index(1) if any(bits[p:]) else None
        label = why_failed(pair, keep, i, ready)
        rec[label] += 1
        if i is not None and ready:
            alone = impact(pair, i, light[i])
            ordinary = impact(pair, i, 0)
            rec["timed"] += 1
            rec["arrival_hurt"] += max(alone) > 0
            rec["material_hurt"] += max(ordinary) > 0
            if label == "passed":
                rec["early_alone_free"] += max(alone) <= 0
                if "passed" not in examples:
                    examples["passed"] = dict(
                        bits=bits,
                        at=i + 1,
                        arrival_delta=alone,
                        material_delta=ordinary,
                        actual=[r[i : i + 2] for r in pair],
                        costs=[
                            metrics(x) for x in (keep[0], pair[0], keep[1], pair[1])
                        ],
                    )
    return dict(counts=rec, totals=billing, examples=examples, digest=trace.hexdigest())


def collect(sample):
    stats = {k: report(sample, k) for k in FLOWS}
    m = stats["coupled"]["counts"]
    tests = dict(
        rate=m["passed"] * 2 >= m["days"],
        stable=m["false_stop"] == 0,
        early_only=stats["early"]["counts"]["passed"] == 0,
        short_loss=stats["short"]["counts"]["loss"] > 0,
        rotate_loss=stats["rotate"]["counts"]["loss"] > 0,
        price=m["passed"] > 0 and m["early_alone_free"] == 0,
    )
    return dict(
        size=SIZES[sample], stats=stats, tests=tests, passed=all(tests.values())
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sample", choices=SIZES)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    result = collect(args.sample)
    if args.check:
        assert json.loads(json.dumps(result)) == json.loads(
            (HERE / f"load_{args.sample}.json").read_bytes()
        )
        print("All coupled and separated stages, costs and tests agree.")
    else:
        print(json.dumps(result, sort_keys=True, indent=2))
