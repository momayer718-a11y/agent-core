"""Post hoc accounting of the already registered sixth-position pairs."""

from audit_site import csv_output, csv_rows, ensure
from views import read_trace


def compare_sixth(data):
    get = lambda key: csv_rows(data[f"check_{key}.csv"])
    cases = get("cases")
    clock = [r["arrivalA_arrivalB"] for r in get("arrivals")]
    tapes = [r["outsideA_queueA_outsideB_queueB"] for r in get("traces")]
    trial = {(int(r["id"]), r["policy"]): r for r in get("runs") if r["policy"] in ("now", "wrong")}

    def local(index, policy, side):
        dates = clock[int(cases[index]["calendar"])]
        series = tapes[int(trial[index, policy]["trace"])]
        jobs, times = read_trace(dates, series)
        return [(event[1], times[k][0], times[k][2])
                for k, event in jobs.items() if event[0] == side]

    output = []
    for r in get("break"):
        if r["policy"] != "wrong" or r["position"] != "6":
            continue
        left, right = int(r["base"]), int(r["id"])
        slots = [local(left, "wrong", side)[7] for side in "AB"]
        ensure(sum(s - a for a, s, f in slots) == 1, "not a single wait")
        side = "A" if slots[0][0] < slots[0][1] else "B"
        x, y = [local(i, "wrong", side) for i in (left, right)]
        savings = []
        for i, row in zip((left, right), (x, y)):
            a, s, f = row[7]
            instant = local(i, "now", side)[7]
            ensure(a == instant[0] and s == a + 1, "decision tick")
            savings.append(instant[2] - f)
        earnings = [trial[i, "wrong"] for i in (left, right)]
        output.append([left, right, side, int(side == cases[left]["fixed"]),
                       int(x[:7] == y[:7] and x[7][0] == y[7][0]), int(x == y),
                       *savings, *(z["both"] for z in earnings),
                       *(z["net"] for z in earnings)])
    return csv_output(("plain gap waiter fixed same_before same_complete "
                       "saved_plain saved_gap joint_plain joint_gap net_plain net_gap").split(), output)
