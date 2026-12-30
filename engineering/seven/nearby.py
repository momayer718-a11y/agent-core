"""Additional engineering diagnostics on exactly the earlier import, without deleting any rows."""

import argparse
import json
from collections import Counter

# The importer selects the matching source checkout, if present.
from bridges import HERE, pack, records, review

from corework.localscope import _check


def collect(full):
    studies = json.loads((HERE / "bridges.json").read_text())
    out = {}
    for name in ("five", "contacts", "delayed", "leaked"):
        lo = 81001 if name == "five" else 85001
        length = studies[name]["counts"]["days"] if full else 1
        stats = Counter()
        sample = {}
        for seed in range(lo, lo + length):
            tasks = list(records(seed, name))
            cols = list("abcde") if name == "five" else ["left_pad", "right_pad"]
            case, _ = pack(tasks, cols, name)
            names = case["plan"]["columns"]
            # Reconstruct the projections directly from the original items.
            # No preceding result can be pending because periods are 32 ticks.
            examples = []
            labels = {}
            seen = {}
            collision = False
            for j, (features, action, before, now) in enumerate(tasks):
                values = list(features)
                if name == "leaked":
                    values.append(before[8])
                elif name == "delayed":
                    values.append(None)
                result = _check(
                    names, {"missing": [], "values": values}, examples, labels
                )
                delta = [now[i] - before[i] for i in [4, 7]]
                label = (
                    "gain"
                    if max(delta) <= 0 and min(delta) < 0
                    else "harm"
                    if max(delta) > 0
                    else "flat"
                )
                stats["rows"] += 1
                stats["cost_" + label] += 1
                key = result["state"]
                stats[key] += 1
                if key == "consistent":
                    stats["supported_" + label] += 1
                tag = "harm" if key == "consistent" and label == "harm" else None
                if collision:
                    stats["global_conflict"] += 1
                    stats["inside_" + key] += 1
                    if not tag and key == "consistent":
                        tag = "elsewhere"
                if tag and tag not in sample or (j == len(tasks) - 1 and seed == lo):
                    row = review(
                        case, 32 * len(tasks), focus=f"r{j + 1}", local_scope=True
                    )["rows"][0]
                    assert row["prior"]["local_scope"] == result
                    assert (row["prior"]["state"] == "conflict") == collision
                    assert row["outcome"]["label"] == label
                    if tag:
                        sample.setdefault(
                            tag,
                            {
                                "seed": seed,
                                "id": j + 1,
                                "values": values,
                                "prior": row["prior"]["state"],
                                "witness": result["gain"][0],
                                "outcome": label,
                                "change": delta,
                            },
                        )
                k = f"r{j + 1}"
                examples.append({"id": k, "values": values})
                labels[k] = label == "gain"
                if seen.setdefault(tuple(values), labels[k]) != labels[k]:
                    collision = True
        if full:
            census = studies[name]["counts"]
            for part in ("rows", "cost_gain", "cost_harm", "cost_flat"):
                assert census.get(part, 0) == stats[part]
            assert census.get("conflict", 0) == stats["global_conflict"]
        out[name] = {"counts": stats, "examples": sample}
    assert out["contacts"]["counts"] == out["delayed"]["counts"]
    return out


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable checks")
    p = argparse.ArgumentParser()
    p.add_argument("--full", action="store_true")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    data = collect(a.full)
    if a.check:
        if a.full:
            assert data == json.loads((HERE / "nearby.json").read_text())
        print("local projection checks", a.full)
    else:
        print(json.dumps(data, indent=2, sort_keys=True))
