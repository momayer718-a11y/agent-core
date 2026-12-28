"""Paired comparisons on the fixed cases. Reason ambiguity is a post-hoc diagnostic."""
from collections import Counter
import json
from pathlib import Path


def comparisons(rows):
    outcomes = {"lookup_only": [], "reread_only": [], "both": [], "neither": [],
                "early_only": [], "full_only": [], "certain_stop_unclear_reason": [],
                "unique_reason_multiple_histories": []}
    transitions = Counter()
    for r in rows:
        name, a = r["id"], r["answers"]
        x, y, z = a["lookup"], a["reread"], a["full"]
        for metric in ("reads", "rounds", "wait"):
            assert x[metric] == y[metric]
        assert all(a[m]["reason"] == a["single"]["reason"] for m in ("twin", "label"))
        which = {(True, False): "lookup_only", (False, True): "reread_only",
                 (True, True): "both", (False, False): "neither"}[x["supported"], y["supported"]]
        outcomes[which].append(name)
        if x["supported"] != z["supported"]:
            outcomes["early_only" if x["supported"] else "full_only"].append(name)
        if x["reason"] == "ambiguous" and "once" not in x["possible"]:
            outcomes["certain_stop_unclear_reason"].append(name)
        if x["supported"] and x["worlds"] > 1:
            outcomes["unique_reason_multiple_histories"].append(name)
        transitions[y["decision"] + " -> " + x["decision"]] += 1
    return dict(n=len(rows), sizes={k: len(ids) for k, ids in outcomes.items()}, ids=outcomes,
                reread_to_lookup=transitions, lookup_reasons=Counter(r["answers"]["lookup"]["reason"] for r in rows),
                false_stop_reasons=Counter(r["answers"]["lookup"]["reason"] for r in rows
                                           if r["fact"] == "once" and r["answers"]["lookup"]["decision"] != "use"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    here = Path(__file__).resolve().parent
    rows = [r for b in ("dev", "blind") for r in json.loads((here / (b+".json")).read_bytes())["rows"]]
    print(json.dumps(comparisons(rows), indent=2))
