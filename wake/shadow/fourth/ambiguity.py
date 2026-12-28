"""Post-hoc finite indistinguishability checks on anonymous answer vectors."""
from collections import Counter, defaultdict
import json
from pathlib import Path

from dynamics import PANELS


def partitions(rows, fields, positive):
    groups = defaultdict(Counter)
    for row in rows:
        visible = tuple(tuple(row["answers"][f]) for f in fields)
        groups[visible][row["mechanism"] in positive] += 1
    mixed = [group for group in groups.values() if len(group) == 2]
    return dict(signatures=len(groups), mixed_groups=len(mixed), ambiguous_rows=sum(map(Counter.total, mixed)),
                min_errors=sum(min(group.values()) for group in mixed))


def analyze(rows):
    result = {}
    for n in (1, 14, 15, 16, 17):
        result[str(n)] = {target: partitions(rows, PANELS[:n], codes)
                          for target, codes in (("relay", "RPUD"), ("capacity", "UDXCJ"), ("probe", "L"))}
    by_id = {(r["mechanism"], tuple(r["params"])): r["answers"] for r in rows}
    collision = {}
    for pair in ("RG", "RF", "RS", "RU", "LN"):
        matches = Counter()
        for (k, params), left in by_id.items():
            if k != pair[0]:
                continue
            right = by_id[pair[1], params]
            for level in (14, 15, 16, 17):
                matches[str(level)] += all(left[f] == right[f] for f in PANELS[:level])
        collision[pair] = dict(matches)
    examples = {}
    for r in rows:
        if r["params"] == [2, 0, 1, 2]:
            ans = r["answers"]
            examples[r["mechanism"]] = {k: ans[k] for k in ("base", "off", "blank", "foreign",
                                                           "skeleton", "reopen", "splice1", "splice2", "splice3")}
    assert len(examples) == 13 and all(v["base"] == [3, 0, 1] for v in examples.values())
    return dict(by_visible_panels=result, pair_matches=collision,
                same_score=dict(params=[2, 0, 1, 2], outputs=examples))


if __name__ == "__main__":
    directory = Path(__file__).resolve().parent
    rows = [json.loads(line) for i in range(1, 5) for line in (directory / f"batch{i}.jsonl").read_bytes().splitlines()]
    print(json.dumps(analyze(rows), indent=2))
