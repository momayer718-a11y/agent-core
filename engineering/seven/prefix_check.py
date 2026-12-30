"""Audit the same imported days, appending only receipts so far.

Compares each decision with and without a physically available suffix.
Uses a direct scan of all projections to test the installed local-scope result.
No new schedules, choices, or outcomes.
"""

import argparse
import json
from collections import Counter

# The importer selects the matching source checkout, if present.
from bridges import HERE, pack, records

from corework.precedent import _Evidence, _prior


def scan(cols, target, old, actual):
    # Enumerate the literal set of names matching a given projection.
    names = [row[0] for row in old]
    signs = [row[2] for row in old]
    width = len(cols)
    all_mask = (1 << width) - 1
    diffs = [sum(1 << c for c in range(width) if row[1][c] != target[c]) for row in old]
    groups = {}
    for mask in range(all_mask + 1):
        matches = [i for i, d in enumerate(diffs) if not mask & d]
        groups[mask] = (matches, {signs[i] for i in matches})
    same, full_labels = groups[all_mask]
    if len(full_labels) == 2:
        assert actual == dict(
            state="conflict",
            mode="withheld",
            gain=[],
            other=[],
            clash=[
                next(names[i] for i in same if signs[i] == sign)
                for sign in (True, False)
            ],
        )
        return
    exact = len(set(signs)) < 2
    assert actual["mode"] == ("exact" if exact else "local")
    assert actual["clash"] is None
    seen = []
    for field, sign in (("gain", True), ("other", False)):
        expected = {}
        for mask, (ids, labels) in groups.items():
            if labels != {sign}:
                continue
            if exact and mask != all_mask:
                continue
            keys = tuple(c for c in range(width) if mask & (1 << c))
            if not exact and any(groups[mask ^ (1 << c)][1] == {sign} for c in keys):
                continue
            expected[tuple(cols[c] for c in keys)] = [names[i] for i in ids]
        entries = actual[field]
        assert len(entries) == len(expected)
        assert {tuple(e["columns"]): e["matches"] for e in entries} == expected
        for e in entries:
            columns = e["columns"]
            if exact:
                assert e["necessary"] is None
                continue
            assert set(e["necessary"]) == set(columns)
            for key, name in e["necessary"].items():
                _, peer, truth = old[names.index(name)]
                assert truth != sign
                assert [
                    col
                    for c, col in enumerate(cols)
                    if col in columns and peer[c] != target[c]
                ] == [key]
        if expected:
            seen.append(field)
    assert (
        actual["state"]
        == {
            (): "unseen",
            ("gain", "other"): "ambiguous",
            ("gain",): "consistent",
            ("other",): "opposed",
        }[tuple(seen)]
    )


def verify_day(seed, mode, total):
    work = list(records(seed, mode))
    features = list("abcde") if mode == "five" else ["left_pad", "right_pad"]
    case, _ = pack(work, features, mode)
    plan = case["plan"]
    all_rows = case["events"]
    full = _Evidence(plan)
    full.add(all_rows)
    partial = _Evidence(plan)
    end = 32 * len(work)
    inserted = 0
    old = []
    expected_labels = {}
    for i, (inputs, action, base, trial) in enumerate(work):
        label = f"r{i + 1}"
        at = plan["decisions"][i]["at"]
        cut = at + 1
        stop = inserted
        while stop < len(all_rows) and all_rows[stop]["seen"] < cut:
            stop += 1
        partial.add(all_rows[inserted:stop], upper=cut)
        inserted = stop
        assert label not in partial.pairs and len(partial.pairs) == i
        live = _prior(partial, label, cut, False, True)
        archived = _prior(full, label, cut, False, True)
        assert live == archived
        assert live["usable"] == list(expected_labels)
        assert not live["pending"] and not live["late"]
        assert full.acts[label][0] == action
        target = list(inputs)
        if mode == "leaked":
            target.append(base[8])
        if mode == "delayed":
            assert live["target"]["missing"] == [2] and not live["settled"]
            assert live["local_scope"]["state"] == "missing"
            later = _prior(full, label, end, False, True)
            assert later["target"]["late"] == [2] and later["settled"]
            target.append(None)
        else:
            assert live["settled"]
            later = live
        assert later["target"]["values"] == target
        actual = later["local_scope"]
        scan(plan["columns"], target, old, actual)
        state = actual["state"]
        assert (later["state"] == "conflict") == any(
            len(v) == 2 for v in classes(old).values()
        )
        if later["state"] == "conflict":
            total["global_conflict"] += 1
            total["inside_" + state] += 1
        # Both given timelines are calculated before classification.
        # C is first and is unchanged in both alternatives.
        if mode != "five":
            assert base[8] == trial[8]
        outcome = (
            "harm"
            if trial[4] > base[4] or trial[7] > base[7]
            else ("flat" if trial[4] == base[4] and trial[7] == base[7] else "gain")
        )
        assert full.pairs[label]["label"] == outcome
        total["rows"] += 1
        total[state] += 1
        total["cost_" + outcome] += 1
        if state == "consistent":
            total["supported_" + outcome] += 1
        old.append((label, target, outcome == "gain"))
        expected_labels[label] = outcome
    partial.add(all_rows[inserted:])
    assert (partial.pairs, partial.acts, partial.cells) == (
        full.pairs,
        full.acts,
        full.cells,
    )


def classes(history):
    result = {}
    for _, features, sign in history:
        result.setdefault(tuple(features), set()).add(sign)
    return result


def check(full):
    old = json.loads((HERE / "nearby.json").read_bytes())
    count = 0
    for mode in ("five", "contacts", "delayed", "leaked"):
        lo, number = (81001, 512) if mode == "five" else (85001, 32)
        total = Counter()
        for seed in range(lo, lo + (number if full else 1)):
            verify_day(seed, mode, total)
        if full:
            assert dict(total) == old[mode]["counts"]
        count += total["rows"]
        print(mode, total["rows"], "identical prefixes and projections", flush=True)
    assert count == (40960 if full else 440)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("checks required")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--full", action="store_true")
    check(args.parse_args().full)
