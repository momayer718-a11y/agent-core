"""Score the unchanged old table. Keep all runs, including clean ones."""

from collections import Counter

from decisionlog import replay
from policy import METHODS


def score(trace, summary):
    if len(trace) != 17 or "".join(k for k, _ in trace) != "S" + "QPRO"*4:
        raise ValueError("wrong release order")
    bound = trace[0][1]
    events = []
    for t in range(4):
        q, issued, result, received = (row[1] for row in trace[1 + 4*t:5 + 4*t])
        if len(issued) != len(METHODS) or len(received) != len(issued):
            raise ValueError("incomplete decision")
        if any(p["query"] != q or p["version"] != bound["version"] for p in issued):
            raise ValueError("request or version mismatch")
        if any(o["outcome"] != result for o in received):
            raise ValueError("wrong receipt")
        events.extend(issued)
        events.extend(received)
    rows = replay(events)
    for m in METHODS:
        arm = [r for r in rows if r["id"].split(".")[0] == m]
        counter = summary.setdefault(m, Counter(
            runs=0, clean=0, early=0, onsite=0, missed=0, held=0, saved=0,
            cost=0, retained=0, remaining=0, pending=0, unanswered=0))
        if len(arm) != 4 or [r["tick"] for r in arm] != [1, 2, 3, 4]:
            raise ValueError("incomplete arm")
        counter["runs"] += 1
        first = None
        for row in arm:
            hold = row["hold"]
            if m != "onsite" and hold != (row["query"] in bound["ranges"][m]):
                raise ValueError("changed scope")
            if row["proposal"] is None:
                counter["unanswered"] += 1
                continue
            if row["outcome"] is None:
                counter["pending"] += 1
                continue
            wrong = row["proposal"] != row["outcome"]
            counter["held"] += hold
            if wrong:
                counter["saved" if hold else "remaining"] += 1
                if first is None:
                    first = row["tick"]
                    timing = "missed" if not hold else "onsite" if m == "onsite" else "early"
                    counter[timing] += 1
                    if timing == "early":
                        counter["lead_" + str(first)] += 1
            else:
                counter["cost" if hold else "retained"] += 1
        if any(r["proposal"] is None or r["outcome"] is None for r in arm):
            raise ValueError("this fixed trial requires fully scored requests")
        counter["clean"] += first is None


def finish(summary):
    result = {}
    for name, counts in summary.items():
        counts = dict(counts)
        counts["lead"] = [counts.pop("lead_" + str(i), 0) for i in range(1, 5)]
        counts["feedback_only_first"] = counts["missed"]
        counts["clean_cost"] = counts["clean"] * (2 if name in ("both", "fixed2") else 1)
        result[name] = counts
    return result
