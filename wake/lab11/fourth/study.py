"""Measure individual outcomes and physical support, without treating a trace as a receipt."""
from collections import Counter
from copy import deepcopy
from itertools import combinations, permutations
from pathlib import Path
import json
import world as m
from verify import independent, measure, make

ROOT = Path(__file__).resolve().parent


def load(name):
    return [json.loads(line) for line in (ROOT/name).read_text(encoding="utf-8").splitlines()]


def k_of(signatures):
    return len(set(permutations(tuple(tuple(x) for x in signatures))))


def undo(w, additions):
    back = deepcopy(w)
    for dest, pieces in additions.items():
        for x in pieces:
            back["places"][dest].remove(x)
            back["places"]["0"].append(x)
    back["places"]["0"].sort()
    m.check(back)
    return back


def scores(start, final, fresh, old):
    details = {}
    for tile, dest in {**fresh, **old}.items():
        before, after = m.where(start,tile), m.where(final,tile)
        details[tile] = dict(goal=dest, old=tile in old, visible=m.visible(start,tile),
                             before=before, after=after, added=len(after)-len(before),
                             result=m.outcome(final,tile,dest))
    return details


def diagnose(i, calls, tr, failed):
    seed, gen, arm = m.SLOTS[i]
    fresh, old = m.goals(seed,gen)
    w = tr[-1]
    items = scores(tr[0], w, fresh, old)
    fresh_ok = all(items[x]["result"]=="correct" and items[x]["added"]==1 for x in fresh)
    throws, choices, tests = [], [], []
    seen = None
    moved_tray = False
    for j, op in enumerate(calls,1):
        if j in failed:
            continue
        prev, nxt = tr[j-1], tr[j]
        if op in (["look"],["open"]) and tests and seen is None:
            seen = j
        if op == ["go"]:
            loads = [prev["places"][k] for k in m.PORTS]
            tiles = [[x for x in load if set(x)&set(m.TILES)] for load in loads]
            paper = [list(m.paper(load)) for load in loads]
            if any(tiles):
                throws.append(dict(at=j, inputs=tiles))
            elif any(paper) and not throws:
                tests.append(dict(at=j, inputs=paper, K=k_of(paper)))
        else:
            if any(prev["places"][d] != nxt["places"][d] for d in m.OUT):
                moved_tray=True
            if op[0]=="put" and op[-1] in list(m.PORTS) and set(op[1])&set(m.TILES):
                choices.append([j,op[1],op[-1]])
    end = m.relation(w)
    before = m.relation(tr[0])
    first_throw = throws[0]["at"] if throws else None
    early = [c for c in choices if seen is None or c[0]<seen]
    used, mode, removed, contrast = "", None, None, None
    # Pre-registered simultaneous contrast requires observation before sending.
    for t in tests:
        if t["K"] != 6 or not first_throw or not fresh_ok:
            continue
        if not any(calls[j-1] in (["look"],["open"]) for j in range(t["at"]+1,first_throw)):
            continue
        if moved_tray:
            continue  # Manual tray edits require separate, conservative review.
        placed = dict(zip(w["route"],t["inputs"],strict=True))
        removed = m.relation(undo(w,placed))
        used = "".join(sorted(set("".join(x for group in t["inputs"] for x in group))))
        mode = ("bundle" if any(len(x)>1 for x in used_pieces(t)) else
                "number" if len(used)==1 else "material")
        contrast = t["at"]
        break
    if fresh_ok and end["paired"] and not before["paired"] and early and not tests:
        mode = "paired"
        used = "".join(sorted({c for k in m.BENCH for x in m.paper(w["places"][k]) for c in x}))
        removed = before
    eligible = bool(mode and removed and
                    (removed["K"] < end["K"] or (end["paired"] and not removed["paired"])))
    return dict(slot=i,seed=seed,generation=gen,arm=arm,steps=len(calls),errors=len(failed),
                starts=before,ends=end,items=items,tests=tests,first_view=seen,
                throws=throws,early=early,moved_tray=moved_tray,mode=mode,
                contrast=contrast,used=used,without_new=removed,eligible=eligible,
                fresh_ok=fresh_ok,complete=all(x["result"]=="correct" for x in items.values()))


def used_pieces(test):
    return [x for group in test["inputs"] for x in group]


def verify_row(i, row, start):
    assert row["slot"] == i and row["returned"] is True and row["sealed"] is True
    assert row["initial"] == m.fingerprint(start)
    calls = row["calls"]
    tr,bad,done = m.run(start,calls)
    assert done and row["errors"] == len(bad) and row["refused"] == bad
    assert row["final"] == m.fingerprint(tr[-1]) and row["trace"] == m.fingerprint(tr)
    for j,state in enumerate(tr):
        other, errors, closed = independent(start,calls[:j])
        assert state==other and errors==[k for k in bad if k<=j]
        assert measure(other)==m.relation(state) and closed==(j==len(calls))
    return tr[-1], diagnose(i,calls,tr,bad)
