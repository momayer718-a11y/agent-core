"""Post-development signs and counts. Disagreements are tallied, not discarded."""

from collections import Counter
import audit


def outputs(stage):
    comparisons = []
    rows = audit.read("transfer_"+stage+"_rejoin")
    for rule in ("forward", "reverse"):
        for group in ("spaced", "burst", "all"):
            counts = Counter()
            for r in rows:
                if group != "all" and r["band"] != group:
                    continue
                counts["runs"] += 1
                w, p = audit.ordered(r)
                source = "1" if rule == "forward" else "0"
                first = int(r["first"])
                predicted = []
                if first >= 0 and w[first] == source:
                    for t in range(first+1, len(w)):
                        if w[t] != source:
                            predicted.append(t)
                            if source == "0" or p[t] == "0":
                                break
                a, b = audit.decode(r["type"][9:]), audit.decode(r[rule][9:])
                changed = [t for t in range(len(w)) if a[t][0] != b[t][0]]
                counts["wrong_list"] += int(predicted != changed)
                counts["changed"] += bool(changed)
                for t in changed:
                    delta = sum(a[t])-sum(b[t])
                    expected = 4 if w[t] == p[t] else -1 if rule == "forward" else -6
                    counts["wrong_sum"] += int(delta != expected)
                    counts["net"] += delta
                    counts["good" if delta > 0 else "bad"] += 1
            comparisons.append([rule, group, *(counts[k] for k in
                               ("runs", "changed", "good", "bad", "net", "wrong_list", "wrong_sum"))])
    return {"transfer_"+stage+"_law.csv": audit.sheet(
        "method group runs changed good bad net wrong_list wrong_sum", comparisons)}
