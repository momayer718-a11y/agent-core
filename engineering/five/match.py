"""Read only E1's pinned, already published 576 synthetic schedules. Never run a new race."""

from collections import Counter
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if (ROOT / "corework/pairing.py").exists():
    sys.path.insert(0, str(ROOT))
from corework.balance import balance  # noqa: E402
from corework.pairing import pair_balance, rejoin_balance  # noqa: E402


def load(directory=None):
    spec = json.loads((HERE / "inventory.json").read_bytes())["lines"]["E1"]

    def read(name):
        if directory is None:
            body = subprocess.check_output(
                ["git", "-C", ROOT, "show", spec["head"] + ":" + spec["folder"] + "/" + name]
            )
        else:
            body = (Path(directory) / name).read_bytes()
        if sha256(body).hexdigest() != spec["files"][name]:
            raise ValueError("reference differs")
        return json.loads(body)

    records = read("FIELD.json")
    assert len(records) == 576
    return records, read("ALIGN.json")["contrast"]


def arm(row, name):
    mechanism, a, b, orders = row["case"]
    assert mechanism == "later" and len(a) == len(b) == len(orders) == 16
    left, right, losers, _ = row["arms"]["now" if name == "base" else "contrast"]
    ready, jobs, events = {}, {}, []
    order = {}
    for i, first in enumerate(map(int, orders)):
        pair = []
        for s, side in enumerate("AB"):
            arrival = 8 * i + int((a, b)[s][i])
            wait, queue = divmod(int((left, right)[s][i]), 3)
            sent = arrival + wait
            start = sent + queue
            end = start + 1
            key = side + str(i + 1)
            jobs[key] = [side, arrival, 1, 2]
            ready[key] = arrival
            # Replay inputs are known at the start. This is not a claim about physical timestamps.
            order[key] = [first, 0]
            events.append(dict(arm=name, id=key, times=[sent, start, end], seen=end))
            pair.append((sent, queue))
        loser = 1 - first if pair[0][0] == pair[1][0] else None
        assert losers[i] == ("." if loser is None else str(loser))
        assert [x[1] for x in pair] == [2 * int(s == loser) for s in range(2)]
    return dict(
        jobs=jobs,
        capacity=1,
        ready=ready,
        events=sorted(events, key=lambda x: x["seen"]),
        conditions=dict(order=order, reset={k: [1, 0] for k in jobs}),
    )


def packet(records, trial, reference=None, unknown=False):
    if reference is None:
        reference = trial
    p = dict(
        required=["order", "reset"],
        base=arm(records[reference], "base"),
        trial=arm(records[trial], "trial"),
    )
    if unknown:
        p["trial"]["conditions"].pop("order")
    return p


def unchecked(data):
    base, trial = data["base"], data["trial"]
    assert base["jobs"] == trial["jobs"] and base["ready"] == trial["ready"]
    case = {k: base[k] for k in ("jobs", "ready", "capacity")}
    events = sorted(base["events"] + trial["events"], key=lambda x: x["seen"])
    return balance(dict(case, events=events), 129)["verdict"]


def exercise(records, expected, grid):
    tally = Counter()
    withheld = Counter()
    for j, rec in enumerate(records):
        truth = pair_balance(packet(records, j), 129)
        assert truth["pairing"] == "matched" and truth["view"]["state"] == "complete"
        actual = truth["view"]["verdict"]
        assert actual == unchecked(packet(records, j))
        assert not actual["clean_joint"]
        unknown = pair_balance(packet(records, j, unknown=True), 129)
        assert (
            unknown["pairing"] == "unknown"
            and unknown["unknown"] == 32
            and unknown["view"] is None
        )
        for i in range(j % 36, 576, 36) if grid else [(j - 36) % 576]:
            p = packet(records, j, i)
            raw = unchecked(p)
            guard = pair_balance(p, 129)
            agree = rec["case"][3] == records[i]["case"][3]
            tally.update(
                count=1,
                equal_order=int(agree),
                paired=int(actual["joint"]),
                reported=int(raw["joint"]),
                paired_net=actual["net"],
                reported_net=raw["net"],
                false_gain=int(raw["joint"] and not actual["joint"]),
                hidden_gain=int(actual["joint"] and not raw["joint"]),
            )
            assert guard["pairing"] == ("matched" if agree else "different")
            if agree:
                assert guard == truth and raw == actual
            else:
                assert guard["view"] is None
                withheld.update(
                    count=1,
                    formerly_false=int(raw["joint"] and not actual["joint"]),
                    formerly_hidden=int(actual["joint"] and not raw["joint"]),
                    real_joint=int(actual["joint"]),
                )
    assert all(expected[k] == v for k, v in tally.items())
    return dict(original=576, no_order_unknown=576, paired_or_shifted=tally, withheld=withheld)


def shifted(records):
    return dict(
        required=["order", "reset"],
        base=[arm(records[(n - 36) % 576], "base") for n in range(576)],
        trial=[arm(row, "trial") for row in records],
    )


def rejoin(records):
    batch = shifted(records)
    report = rejoin_balance(batch, 129)
    summary = report["summary"]
    assert summary["complete"] == summary["compared"] == 576
    assert summary["joint"] == 104 and summary["net"] == 486
    assert summary["clean_joint"] == 0 and summary["harmed"] == 154
    found = {}
    capacities = Counter()
    seen = []
    for group in report["groups"]:
        assert len(group["base"]) == len(group["trial"])
        capacities[str(len(group["base"]))] += 1
        seen += group["base"]
        for item in group["results"]:
            j = item["trial"]
            assert j not in found
            assert (j + 36) % 576 in group["base"]
            found[j] = item["verdict"]
            assert found[j] == unchecked(packet(records, j))
    assert len(found) == 576 and sorted(seen) == list(range(576))
    return dict(counts=summary, multiplicities=capacities, all_verdicts_match=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--source", type=Path, help="directory with the pinned FIELD.json and ALIGN.json"
    )
    task = ap.add_mutually_exclusive_group()
    task.add_argument(
        "--grid", action="store_true", help="also reproduce all 9216 existing combinations"
    )
    task.add_argument("--batch", action="store_true", help="export all cyclically shifted runs")
    task.add_argument("--check", action="store_true")
    task.add_argument("--case", type=int, help="export a case by its zero-based E1 index")
    ap.add_argument("--base-index", type=int)
    ap.add_argument("--unknown", action="store_true")
    args = ap.parse_args()
    if args.case is None and (args.base_index is not None or args.unknown):
        ap.error("provide --case")
    if any(i is not None and not 0 <= i < 576 for i in (args.case, args.base_index)):
        ap.error("case index must be 0..575")
    records, expected = load(args.source)
    if args.batch:
        print(json.dumps(shifted(records), separators=(",", ":"), sort_keys=True))
        return
    if args.case is not None:
        result = packet(records, args.case, args.base_index, args.unknown)
    else:
        result = {
            "cycle": exercise(records, expected["cycle"], False),
            "rejoin": rejoin(records),
        }
        if args.grid:
            result["grid"] = exercise(records, expected["grid"], True)
        if args.check or args.grid:
            frozen = json.loads((HERE / "match.json").read_bytes())
            assert all(frozen[k] == v for k, v in result.items())
            print("Pairing inputs, missing condition guards and reference scores agree")
            return
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    main()
