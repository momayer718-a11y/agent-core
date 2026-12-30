"""Outside comparison of the frozen three-slot and six-slot predictions."""

from collections import Counter, defaultdict

from audit_site import csv_output, csv_rows


def score(data):
    cases = csv_rows(data["check_cases.csv"])
    tapes = [r["outsideA_queueA_outsideB_queueB"].split("/")
             for r in csv_rows(data["check_traces.csv"])]
    matched = csv_rows(data["check_match.csv"])
    groups = defaultdict(Counter)
    for r in csv_rows(data["check_runs.csv"]):
        i = int(r["id"])
        site = cases[i]
        if r["policy"] != "wrong" or site["pause"] != "0":
            continue
        order = site["order"]
        length = int(site["length"])
        key = "fixed" if len(order) == 1 else "turns"
        trails = tapes[int(r["trace"])][2:2 + length]
        first = order[0]
        second = "A" if first == "B" else "B"
        template = "--" + second + (first * 3 if key == "turns" else "")
        observed = ["".join(s for s, j in zip("AB", (0, 2)) if p[j] == "1") or "-"
                    for p in trails]
        misses = sum(k != template[j % len(template)] for j, k in enumerate(observed))
        groups[key].update(n=1, positions=len(trails), failed_runs=int(misses > 0),
                           errors=misses, same_confirmation=int(matched[i]["confirm_pressure"]),
                           same_lag=int(matched[i]["lag_pressure"]))
    fields = "n positions failed_runs errors same_confirmation same_lag".split()
    prediction = csv_output(["order", *fields],
                            ([k] + [row[name] for name in fields] for k, row in sorted(groups.items())))
    shifts = defaultdict(Counter)
    for b in csv_rows(data["check_break.csv"]):
        site = cases[int(b["id"])]
        order = "fixed" if len(site["order"]) == 1 else "turns"
        key = order, b["position"], b["policy"]
        shifts[key].update(n=1, waiting=int(int(b["waits"]) > 0), same=int(b["equal_elapsed"]),
                           changed=int(b["action_changed"]))
    summary = csv_output(["order", "position", "policy", "n", "already_waiting",
                          "same_elapsed", "later_changed"],
                         ((*k, v["n"], v["waiting"], v["same"], v["changed"])
                          for k, v in sorted(shifts.items())))
    return {"predictions.csv": prediction, "natural.csv": summary}
