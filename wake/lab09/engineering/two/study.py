"""Observe, freeze, dispatch to a fresh interpreter, and only then score."""

from collections import Counter
from csv import writer
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys

import learner
import worlds

METHODS = ("current", "zero", "cuts", "singles", "joint", "oracle")


def tab(header, rows):
    stream = StringIO()
    out = writer(stream, lineterminator="\n")
    keys = header.split()
    out.writerow(keys)
    for row in rows:
        assert len(row) == len(keys)
        out.writerow(row)
    return stream.getvalue()


def pretty(data):
    return json.dumps(data, indent=2, ensure_ascii=False)+"\n"


def joined(values):
    return ".".join(map(str, values))


def exchange(packet):
    # No local imports in the receiver. The only data passed are the packet.
    reply = subprocess.run([sys.executable, "-I", "-S", "-B", "receiver.py"],
                           input=json.dumps(packet, separators=(",", ":")),
                           capture_output=True, text=True, check=True)
    if reply.stderr:
        raise RuntimeError(reply.stderr)
    result = json.loads(reply.stdout)
    if tuple(result["methods"]) != METHODS[:-1]:
        raise ValueError("unexpected receiver")
    return result


def compile_books(s, jobs, requests, histories, masks):
    coefficients = learner.chain_masks(s, jobs)
    tokens = {}
    books = []
    lookup = {}
    for erased, _ in masks:
        index = learner.index(s, jobs, erased)
        observations = Counter(raw & ~erased for raw in histories)
        for visible, count in sorted(observations.items()):
            candidates = index[visible]
            rules = learner.freeze(s, coefficients, erased, visible, candidates)
            book = tuple(tokens.setdefault(t, len(tokens)) for t in rules)
            lookup[erased, visible] = len(books)
            books.append((erased, visible, len(candidates), book))
            assert len(candidates) == count, (erased, visible, count)
    packet = {"sources": s, "pairs": learner.future_pairs(s, jobs),
              "requests": requests, "tokens": list(tokens), "books": [r[-1] for r in books]}
    return books, lookup, packet


def files_for_rules(n, books, packet, table):
    fields = "id guess cut_low cut_high must may minimal "+" ".join(METHODS[:-1])
    tokens = []
    for i, (token, grid) in enumerate(zip(packet["tokens"], table, strict=True)):
        cols = ["".join(format(choice, "x") for choice in vector)
                for vector in zip(*grid, strict=True)]
        tokens.append((i, *token[:5], joined(token[5]), *cols))
    out = {f"rules{n}.csv": tab(fields, tokens)}
    splits = (("", books),) if n == 4 else (("a", books[:len(books)//2]),
                                            ("b", books[len(books)//2:]))
    for suffix, group in splits:
        out[f"books{n}{suffix}.csv"] = tab("missing visible possibilities rules",
                                         ((m, v, k, joined(b)) for m, v, k, b in group))
    return out


def sample(n, row, q, live, choice, wiring, real):
    return {"n": n, "missing": row[0], "visible": row[1], "request": list(q),
            "live": live, "decisions": dict(zip(METHODS, choice, strict=True)),
            "wiring_by_source": [list(edge) for edge in wiring], "path": real}


def paired_examples(books, packet, table, answers, availability):
    """Hold query, live sites and per-source conclusions fixed."""
    groups = {}
    examples = {}
    for index, book in enumerate(books):
        for j, token_id in enumerate(answers[index]):
            token = packet["tokens"][token_id]
            if token[3]:
                continue
            for live in availability:
                choice = table[token_id][live][-1]
                key = (j, live, token[3], token[4])
                record = {"missing": book[0], "visible": book[1], "token": token_id,
                          "joint": choice, "minimal": list(token[-1])}
                records = groups.setdefault(key, {})
                cost = choice.bit_count()
                if cost not in records:
                    for other_cost, prev in records.items():
                        name = "different_cost" if cost and other_cost else "different_feasibility"
                        if name not in examples:
                            examples[name] = {"request": list(packet["requests"][j]), "live": live,
                                              "must": token[3], "may": token[4],
                                              "first": prev, "second": record}
                    records[cost] = record
    return examples


def score(n, masks, events, lookup, books, packet, reply):
    s = n-1
    full = (1 << s)-1
    requests = packet["requests"]
    availability = [full]+[full ^ (1 << k) for k in range(s)]
    table, answers = reply["table"], reply["answers"]
    # The actual future routes are first generated here.
    cases = [(edges, history, worlds.marks(edges, requests)) for edges, history in events]
    totals = {}
    pairs = {}
    examples = paired_examples(books, packet, table, answers, availability)
    for erased, kind in masks:
        counts = {}
        joint_comparison = {}
        for loss in ("all", "one_down"):
            for condition in ("stable", "shift"):
                key = (kind, loss, condition)
                counts[loss, condition] = totals.setdefault(key, [[0]*6 for _ in METHODS])
            joint_comparison[loss] = pairs.setdefault((kind, loss), [0]*9)
        observed = {}
        for wiring, old, truth in cases:
            visible = old & ~erased
            idx = lookup[erased, visible]
            for j, path in enumerate(truth):
                key = (visible, j)
                other = observed.setdefault(key, (wiring, path))
                if not path & other[1] and "disjoint" not in examples and visible:
                    examples["disjoint"] = {
                        "missing": erased, "visible": visible, "request": list(requests[j]),
                        "wiring_a": other[0], "path_a": other[1], "wiring_b": wiring, "path_b": path,
                    }
                grid = table[answers[idx][j]]
                changed = worlds.changed(path, s)
                for live in availability:
                    loss = "all" if live == full else "one_down"
                    curr, zero, cuts, singles, joint = plans = grid[live]
                    for condition, target in (("stable", path), ("shift", changed)):
                        found = target & live
                        oracle = found & -found
                        records = counts[loss, condition]
                        for i, read in enumerate((*plans, oracle)):
                            ledger = records[i]
                            if read:
                                price = read.bit_count()
                                ledger[3] += price
                                if target & read:
                                    ledger[0] += 1
                                    ledger[4] += price
                                else:
                                    ledger[1] += 1
                                    if condition == "stable" and i != 1:
                                        raise ValueError((n, erased, visible, j, live, i, target))
                                ledger[5] = max(ledger[5], price)
                            else:
                                ledger[2] += 1
                    vs = joint_comparison[loss]
                    vs[0] += 1
                    for offset, weak in ((1, cuts), (4, singles)):
                        vs[offset] += int(bool(joint) and not weak)
                        vs[offset+1] += int(bool(joint) and joint.bit_count() < weak.bit_count())
                        vs[offset+2] += int(bool(weak) and (not joint or
                                                           joint.bit_count() > weak.bit_count()))
                    vs[7] += int(not joint and bool(path & live))
                    vs[8] += int(not joint and not path & live)
                    for category, present in (
                        ("zero_wrong", zero and not zero & path),
                        ("joint_after_shift_wrong", joint and not joint & changed),
                        ("joint_only", joint and not singles),
                        ("joint_cheaper", joint and joint.bit_count() < singles.bit_count()),
                        ("unknown_despite_live_copy", not joint and path & live),
                    ):
                        if present and category not in examples:
                            oracle = (path & live) & -(path & live)
                            item = sample(n, books[idx], requests[j], live, [*plans, oracle],
                                          wiring, path)
                            item["shifted_path"] = changed
                            examples[category] = item
    rows = []
    for (kind, loss, condition), counters in sorted(totals.items()):
        for method, values in zip(METHODS, counters, strict=True):
            rows.append((kind, loss, condition, method, sum(values[:3]), *values))
    expected = {4: 589824, 5: 2970000}[n]
    for method in METHODS:
        for condition in ("stable", "shift"):
            assert sum(r[4] for r in rows if r[3] == method and r[2] == condition) == expected
    return {
        f"scores{n}.csv": tab("loss live world method cases correct wrong unresolved reads "
                              "correct_reads largest", rows),
        f"pairs{n}.csv": tab("loss live cases new_vs_cuts fewer_vs_cuts worse_vs_cuts "
                             "new_vs_singles fewer_vs_singles worse_vs_singles "
                             "unresolved_live unresolved_no_copy",
                             ((*k, *v) for k, v in sorted(pairs.items()))),
        f"cases{n}.json": pretty(examples),
    }


def outputs(n):
    jobs, requests = worlds.layout(n)
    masks = list(worlds.omissions(n))
    events = worlds.ordinary(n, jobs)
    books, lookup, packet = compile_books(n-1, jobs, requests, [r[1] for r in events], masks)
    reply = exchange(packet)
    files = files_for_rules(n, books, packet, reply["table"])
    files.update(score(n, masks, events, lookup, books, packet, reply))
    return files
