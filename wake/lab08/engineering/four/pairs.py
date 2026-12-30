"""Check label symmetry and observational equivalence, including time of issue."""

from collections import Counter

from run_grid import checked, table
from strata import by_name


def load_run(outputs, prefix):
    get = lambda name: by_name(outputs, prefix, name)
    cases = get("cases")
    scores = {(int(s["id"]), s["policy"]): s for s in get("scores")}
    flows = [row["request_output_stroke_a_b"].split("/") for row in get("flows")]
    notes = [row["record"] for row in get("notes")]
    logs = [[notes[int(n)] for n in row["notes"].split("/")] for row in get("tapes")]
    return cases, scores, flows, logs


def exchange(note):
    old, a, b, pa, pb, full, calls = note.split(".")
    return ".".join((old, b, a, pb, pa, full, calls.translate(str.maketrans("abAB", "baBA"))))


def paired(outputs, prefix):
    cases, _, flows, logs = load_run(outputs, prefix)
    counts = Counter()
    fields = "world distance gap wait rush drive neighbor lead link report".split()
    index = {tuple(c[k] for k in fields): c for c in cases}
    checked(len(index) == len(cases), "unpaired cases")
    for c in cases:
        if c["link"] != "direct":
            continue
        row = tuple(c[k] for k in fields)
        twin = index[row[:-2] + ("bypass", row[-1])]
        checked(all(c[k] == twin[k] for k in
                    ("flow", "tape", "T", "visible", "diff", "pivot")), "hidden outlet leak")
        checked(c["effect"] == c["lead"] and twin["effect"] == "-", "impact test")
        counts[c["world"], "bypass"] += 1
        if c["lead"] == "a":
            flip = index[row[:-3] + ("b",) + row[-2:]]
            checked(flows[int(flip["flow"])] ==
                    [v[:3] + v[4] + v[3] for v in flows[int(c["flow"])]], "name swap")
            checked(logs[int(flip["tape"])] ==
                    [exchange(n) for n in logs[int(c["tape"])]], "asymmetric advice")
            counts[c["world"], "rename"] += 1
            if c["neighbor"] in ("sync", "sync.single", "sync.echo"):
                checked(c["flow"] == flip["flow"] and c["tape"] == flip["tape"]
                        and c["effect"] != flip["effect"], "synchrony test")
                counts[c["world"], "synchronous"] += 1
    return table(["world", "contrast", "pairs"], ((*k, v) for k, v in sorted(counts.items())))


def examples(outputs):
    cases, scores, flows, logs = load_run(outputs, "dev")

    def data(i):
        return flows[int(cases[i]["flow"])]

    def advice(i):
        return logs[int(cases[i]["tape"])]

    checked(data(402)[:21] == data(2544)[:21] and
            advice(402)[:22] == advice(2544)[:22], "different through tick 68")
    checked([data(i)[21][:2] for i in (402, 2544)] == ["11", "10"] and
            [cases[i]["effect"] for i in (402, 2544)] == ["b", "a"] and
            [cases[i]["T"] for i in (402, 2544)] == ["71", "69"], "claim at tick 69")
    checked(scores[2544, "quick"]["first_wrong"] == "61" and
            scores[2544, "quick"]["switch"] == "75", "missing late reversal")
    ids = (4524, 4525, 4526)
    checked(data(ids[0]) == data(ids[1]) == data(ids[2]), "reporting changed outcomes")
    checked([scores[i, "exact"]["call"] for i in ids] == ["-", "b", "B"]
            and all(cases[i]["effect"] == "a" and cases[i]["T"] == "64" for i in ids),
            "reporting example")
    checked(data(384) == data(387) and advice(384) == advice(387) and
            cases[384]["effect"] == "a" and cases[387]["effect"] == "-", "bypass")
    return table(["id", "tick", "request_output_stroke_a_b", "decision_at_close"],
                 ((i, t, data(i)[t - 48], advice(i)[t - 47])
                  for i in (402, 2544, *ids, 384, 387) for t in range(48, 77)))
