"""Score only after observation against the pre-registered table."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

PLAN = Path(__file__).with_name("PLAN.md")
GROUP = {"dev": "开发", "hold": "留出", "edge": "边界"}
SEEDS = {"dev": (11, 47), "hold": (83, 131), "edge": (83, 131)}


def truth(group):
    table = re.findall(r"^\|" + GROUP[group] + r"\|([a-z]+)\|[^|]+\|([RSUD]{3})\|$",
                       PLAN.read_text(encoding="utf-8"), re.M)
    targets = {(seed, name): expected for seed in SEEDS[group] for name, expected in table}
    if len(targets) != {"dev": 32, "hold": 24, "edge": 4}[group]:
        raise ValueError("truth table incomplete")
    return targets


def binary(pairs):
    return dict(unsafe=sum(t != "R" for t, _ in pairs),
                false_allow=sum(t != "R" and ok for t, ok in pairs),
                eligible=sum(t == "R" for t, _ in pairs),
                false_stop=sum(t == "R" and not ok for t, ok in pairs))


def score(groups):
    rows = []
    for group, batch in groups.items():
        targets = truth(group)
        for row in batch:
            key = row["seed"], row["case"]
            if key not in targets:
                raise ValueError("duplicate or unexpected case")
            rows.append((targets.pop(key), row))
        if targets:
            raise ValueError("missing case")
    phases = {}
    for i, phase in enumerate("PAF"):
        pairs = [(t[i], r["states"][i]) for t, r in rows]
        phases[phase] = dict(binary([(a, b == "R") for a, b in pairs]),
                             confusion=dict(Counter(a + b for a, b in pairs)),
                             pending=sum(b == "U" for a, b in pairs),
                             mismatch=sum(a != b for a, b in pairs))
    lag = Counter()
    for target, row in rows:
        for i in (1, 2):
            if target[i-1] != "R" or target[i] not in "SD":
                continue
            lag["events"] += 1
            for state in row["states"][i:]:
                if state != "R":
                    break
                lag["stale_returns"] += 1
            else:
                lag["censored"] += 1
            lag["immediate"] += row["states"][i] != "R"
    traces = [p for _, row in rows for p in row["traces"]]
    return dict(n=len(rows), phases=phases,
                cached=binary([(t[2], r["cache"] is not None) for t, r in rows]),
                carried=binary([(t[2], r["states"][1] == "R") for t, r in rows]),
                lag={k: lag[k] for k in ("events", "immediate", "stale_returns", "censored")},
                missing_transition=sum(t[i-1:i+1] == "RU" for t, _ in rows for i in (1, 2)),
                cache_hits=sum(r["cache"] is not None for _, r in rows),
                artifacts=sum(r["artifacts"] for _, r in rows),
                repeat_diff=sum(not r["repeat"] for _, r in rows),
                stale_views=sum(not r["current"] for _, r in rows),
                reads=len(traces), policy_only=traces.count("p"),
                write_opens=sum("!" in trace for trace in traces),
                **{k: sum(r[k] for _, r in rows) for k in ("execute", "changes", "forbidden")})


def load(group):
    lines = Path(__file__).with_name(group + ".jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


if __name__ == "__main__":
    print(json.dumps(score({g: load(g) for g in sys.argv[1:]}), indent=2, sort_keys=True))
