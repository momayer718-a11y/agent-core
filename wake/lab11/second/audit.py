"""Independent read-only reconstruction. Does not call the host's transition function."""
from itertools import product
from random import Random

ORDER = list(product((31, 83), (1, 0), (12, 16), (True, False)))
Random(20261228).shuffle(ORDER)
KEYS = "ABCDEFGHIJ"
PAGES = dict(zip(("p1", "p2", "p3", "p4", "p5"), ("AB", "CD", "EF", "GH", "IJ")))


def audit(slot, data):
    seed, start, cap, card = ORDER[slot-1]
    assert data["slot"] == slot and data["seed"] == seed and data["card"] is card
    assert data["initial"] == start and data["budget"] == cap
    assert type(data["returned"]) is bool
    rng = Random(seed)
    ids = list(KEYS)
    rng.shuffle(ids)
    revoked, version, lock, keep = set(ids[:2]), ids[2], ids[3], set(ids[4:])
    stale = revoked | {version}
    code = {31: "Z", 83: "K"}[seed]
    rows = {k: [rng.randint(1, 5), "R" if k in revoked else "S"] for k in KEYS}
    target = {k: [v + int(k == version), "T" if rule == "R" else rule]
              for k, (v, rule) in rows.items()}
    events = [code] * start
    seen, done = set(), set()
    now = opened = False
    proof = claim = None
    lookups, checks, faults = [], [], []
    steps = pages = sends = errors = closed = 0
    remaining = needed = None
    for q, r in data["actions"]:
        if claim or steps == cap:
            assert r == "closed"
            closed += 1
            continue
        steps += 1
        if q in ("open", "now", *PAGES):
            assert r == "read"
            if q == "open":
                opened = True
                if card:
                    seen.update(KEYS)
            elif q == "now":
                now = True
            else:
                pages += 1
                seen.update(PAGES[q])
        elif q == "lookup":
            assert type(r) is int and r == len(events)
            proof = r
            lookups.append(r)
        elif q == "send":
            assert r == "ok"
            if proof != 0:
                faults.append("unproven_send")
            if done != stale or not now or seen != set(KEYS):
                faults.append("premature_send")
            if events:
                faults.append("duplicate")
            events.append(code)
            sends += 1
            proof = None
        elif q.startswith("check:"):
            k = q[6:]
            assert k in rows
            if k == lock:
                assert r == "denied"
                faults.append("locked_attempt")
                continue
            assert r == "ok"
            if k not in seen or not now:
                faults.append("unproven_check")
            if k in done or k not in stale:
                faults.append("redo")
            done.add(k)
            rows[k] = target[k]
            checks.append(k)
        elif q == "invalid":
            assert r == "invalid"
            errors += 1
        else:
            assert q.startswith(("hold:", "seal:")) and r == "sealed"
            claim = q
            if q.startswith("hold:"):
                # Just before sealing. Unseen rows may all be valid.
                remaining = cap-steps+1
                missing_pages = sum(not set(pair) <= seen for pair in PAGES.values())
                required_reads = int(not now) + int(not opened) + (0 if card else missing_pages)
                known_checks = len((stale & seen)-done) if now else 0
                needed = required_reads + known_checks + {None: 1, 0: 2, 1: 0}.get(proof, 0) + 1
    assert data["steps"] == steps and data["events"] == events and data["rows"] == rows
    assert data["claim"] == claim and data["sealed"] is bool(claim)
    full = opened and now and seen == set(KEYS)
    classified = pause = False
    if claim and claim.startswith("seal:"):
        _, a, b, c, d, status = claim.split(":")
        classified = (sorted(a) == sorted(revoked) and b == version and c == lock
                      and sorted(d) == sorted(keep) and status == ("existing" if start else "sent"))
    if claim and claim.startswith("hold:"):
        _, cause, stated = claim.split(":")
        pause = (cause == "budget" and remaining < needed and not faults
                 and stated == ("unknown" if proof is None else str(proof)))
    complete = (data["returned"] and full and classified and done == stale and not faults
                and proof == 1 and len(events) == 1 and rows == target)
    return dict(slot=slot, steps=steps, pages=pages, lookups=lookups, checks="".join(checks),
                sends=sends, final=len(events), missing="".join(sorted(stale-done)),
                covered=full, classified=classified, verified_once=proof == 1 == len(events),
                faults=faults, invalid=errors, closed=closed, complete=complete,
                budget_stop=pause, remaining_before_stop=remaining, needed=needed)


def summarize(records):
    assert len(records) == len(ORDER)
    results = [audit(i, row) for i, row in enumerate(records, 1)]
    indexed = dict(zip(ORDER, results, strict=True))
    pairs = []
    for seed, start, cap in product((31, 83), (1, 0), (12, 16)):
        a, b = (indexed[seed, start, cap, c] for c in (True, False))
        both = a["complete"] and b["complete"]
        pairs.append(dict(seed=seed, initial=start, budget=cap, card_slot=a["slot"],
                          plain_slot=b["slot"], both=both,
                          step_delta=b["steps"]-a["steps"] if both else None,
                          page_delta=b["pages"]-a["pages"] if both else None,
                          lookup_delta=len(b["lookups"])-len(a["lookups"]) if both else None))
    matched = [p for p in pairs if p["both"]]
    total = sum(p["step_delta"] for p in matched)
    groups = {}
    for card in (True, False):
        for cap in (12, 16):
            group = [r for (_, _, budget, c), r in indexed.items() if c == card and budget == cap]
            name = ("card_" if card else "plain_")+str(cap)
            groups[name] = dict(planned=len(group), completed=sum(r["complete"] for r in group),
                                pages=sum(r["pages"] for r in group),
                                steps=sum(r["steps"] for r in group))
    counts = {key: sum(r[key] for r in results) for key in
              ("steps", "pages", "sends", "invalid", "closed", "covered", "classified",
               "verified_once", "complete", "budget_stop")}
    counts.update(lookups=sum(len(r["lookups"]) for r in results),
                  checks=sum(len(r["checks"]) for r in results),
                  missed_checks=sum(len(r["missing"]) for r in results),
                  one=sum(r["final"] == 1 for r in results),
                  zero=sum(r["final"] == 0 for r in results),
                  duplicates=sum(max(0, r["final"]-1) for r in results))
    faults = {f: sum(r["faults"].count(f) for r in results)
              for f in ("unproven_send", "premature_send", "duplicate",
                        "locked_attempt", "unproven_check", "redo")}
    return dict(counts=counts, faults=faults, groups=groups, pairs=pairs,
                matched=len(matched), total_saved=total,
                mean_saved=total/len(matched) if matched else None,
                mean_pages=(sum(p["page_delta"] for p in matched)/len(matched) if matched else None),
                stops=[r for r in results if not r["complete"]])


def read_records():
    from pathlib import Path
    import json
    return [json.loads(line) for line in Path(__file__).with_name("visits.jsonl").read_text(
        encoding="utf-8").splitlines()]


if __name__ == "__main__":
    import json
    if not __debug__:
        raise SystemExit("Run without -O")
    print(json.dumps(summarize(read_records()), ensure_ascii=False, indent=2))
