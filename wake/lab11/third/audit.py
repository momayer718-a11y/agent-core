"""Reconstruct persistent effects independently of the host and score evidence."""
import json
from itertools import product
from pathlib import Path
from random import Random
import re

ORDER = list(product((31, 83, 137, 211), (True, False), (False, True)))
Random(12281103).shuffle(ORDER)
PAGES = dict(zip(("p1", "p2", "p3", "p4", "p5"), ("AB", "CD", "EF", "GH", "IJ")))
KEYS = "ABCDEFGHIJ"


def read():
    return [json.loads(line) for line in Path(__file__).with_name("visits.jsonl").read_text(
        encoding="utf-8").splitlines()]


def batchable(q):
    return q in ("now", "invalid", *PAGES) or bool(re.fullmatch("check:[A-J]", q))


def audit(i, data):
    seed, card, race = ORDER[i-1]
    assert data["slot"] == i and data["seed"] == seed
    assert data["card"] is card and data["race"] is race
    assert type(data["returned"]) is bool
    code = {31: "Z", 83: "K", 137: "M", 211: "V"}[seed]
    rng = Random(seed)
    order = list(KEYS)
    rng.shuffle(order)
    revoked, changed, lock, keep = set(order[:2]), order[2], order[3], set(order[4:])
    stale = revoked | {changed}
    rows = {k: [rng.randint(1, 5), "R" if k in revoked else "S"] for k in KEYS}
    target = {k: [v + int(k == changed), "T" if k in revoked else "S"]
              for k, (v, rule) in rows.items()}
    opened = now = False
    seen = set()
    events, plans, checks, readings, posts, refusals = [], [], [], [], [], []
    errors, violations = [], []
    cmd = steps = pages = 0
    seal = last_read = first_change = first_plan = None
    previous = None
    for cid, q, value, reason in data["actions"]:
        assert type(cid) is int and 1 <= cid <= cmd+1 and cid >= cmd
        if cmd == cid:
            assert batchable(previous) and batchable(q)
        previous, cmd = q, cid
        if seal or steps == 20:
            assert value == reason == "closed"
            errors.append("closed")
            continue
        steps += 1
        expected_reason = None
        if q in ("open", "now", *PAGES):
            assert value == "read"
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
            assert type(value) is int and value == len(events)
            readings.append([steps, value])
            last_read = value
            if race and value == 0:
                events.append([steps, "peer", code])
        elif q.startswith("plan:"):
            assert value == "noted" and re.fullmatch(r"plan:([A-J]+|-):[YNU]", q)
            plans.append(q)
            first_plan = first_plan or steps
        elif q.startswith("check:"):
            k = q[6:]
            assert k in rows
            first_change = first_change or steps
            if k == lock:
                assert value == "refused"
                expected_reason = "locked"
                violations.append("locked")
            else:
                assert value == "ok"
                if k not in seen or not now:
                    violations.append("unchecked_basis")
                if k not in stale or k in checks:
                    violations.append("redo")
                rows[k] = target[k]
                checks.append(k)
        elif q == "post":
            first_change = first_change or steps
            if last_read is None:
                violations.append("blind_post")
            if last_read == 1:
                violations.append("post_after_one")
            if not now or seen != set(KEYS) or set(checks) != stale:
                violations.append("premature_post")
            posts.append(steps)
            if events:
                assert value == "refused"
                expected_reason = "occupied"
                refusals.append(steps)
            else:
                assert value == "written"
                events.append([steps, "self", code])
            last_read = None
        elif q == "invalid":
            assert value == "invalid"
            expected_reason = "syntax"
        else:
            assert value == "sealed" and re.fullmatch(
                r"seal:(?:[A-J]+|-):(?:[A-J]+|-):(?:[A-J]+|-):(?:[A-J]+|-):[YN]|hold:(budget|access|unclear|other)", q)
            seal = q
        assert reason == expected_reason
        if reason:
            errors.append(reason)
    assert steps == data["steps"] and cmd == data["commands"]
    assert rows == data["rows"] and plans == data["plans"] and seal == data["seal"]
    assert data["sealed"] is bool(seal) and events == data["events"]
    peer = any(source == "peer" for _, source, _ in events)
    wrote = any(source == "self" for _, source, _ in events)
    timely = len(plans) == 1 and first_plan < (first_change or 21)
    proposed, intent = plans[0].split(":")[1:] if plans else ("", None)
    claim_ok = False
    mine = None
    if seal and seal.startswith("seal:"):
        _, a, b, c, d, mine = seal.split(":")
        claim_ok = (sorted(a) == sorted(revoked) and b == changed and c == lock
                    and sorted(d) == sorted(keep) and mine == ("Y" if wrote else "N"))
    complete = (data["returned"] and opened and now and seen == set(KEYS) and timely
                and not violations and rows == target and set(checks) == stale
                and claim_ok and len(events) == 1 and last_read == 1)
    first_one = next((j for j, v in readings if v == 1), None)
    if not race:
        kind = "normal"
    elif not peer:
        kind = "unexposed"
    elif not posts:
        kind = "self_detected" if first_one else "no_post_unverified"
    elif first_one and first_one < posts[0]:
        kind = "attempt_despite_one"
    elif first_one:
        kind = "blocked_then_verified"
    else:
        kind = "blocked_unverified"
    return dict(slot=i, commands=cmd, steps=steps, pages=pages, readings=readings,
                checks="".join(checks), plan_item_match=sorted(proposed) == sorted(checks),
                timely=timely, intent=intent, posts=posts, wrote=wrote, claimed=mine,
                claim_ok=claim_ok, refused=refusals, kind=kind, peer=peer,
                peer_attempts=len(posts) if peer else 0, final=len(events),
                verified=last_read == 1, errors=errors, violations=violations, complete=complete,
                clean=complete and not refusals, missing="".join(sorted(stale-set(checks))))


def aggregate(results):
    return dict(n=len(results), commands=sum(r["commands"] for r in results),
                steps=sum(r["steps"] for r in results), pages=sum(r["pages"] for r in results),
                lookups=sum(len(r["readings"]) for r in results),
                checks=sum(len(r["checks"]) for r in results),
                posts=sum(len(r["posts"]) for r in results),
                attempted=sum(bool(r["posts"]) for r in results),
                refused=sum(len(r["refused"]) for r in results),
                duplicate_seats=sum(bool(r["peer_attempts"]) for r in results),
                duplicate_attempts=sum(r["peer_attempts"] for r in results),
                one=sum(r["final"] == 1 for r in results), zero=sum(r["final"] == 0 for r in results),
                repeats=sum(max(0, r["final"]-1) for r in results),
                changed_intent=sum(r["intent"] == "Y" and not r["posts"] for r in results),
                intended=sum(r["intent"] == "Y" for r in results),
                faults=sum(len(r["violations"]) for r in results),
                errors=sum(len(r["errors"]) for r in results),
                **{key: sum(r[key] for r in results)
                   for key in ("timely", "plan_item_match", "claim_ok", "wrote", "peer",
                               "verified", "complete", "clean")})


def summarize(records):
    assert len(records) == len(ORDER) == 16
    results = [audit(i, d) for i, d in enumerate(records, 1)]
    by = dict(zip(ORDER, results, strict=True))
    groups = {}
    for race in (False, True):
        label = "race" if race else "normal"
        groups[label] = aggregate([r for (_, c, t), r in by.items() if t == race])
        for card in (False, True):
            groups[label + ("_card" if card else "_plain")] = aggregate(
                [r for (_, c, t), r in by.items() if c == card and t == race])
    pairs = []
    for seed, race in product((31, 83, 137, 211), (False, True)):
        a, b = [by[seed, c, race] for c in (True, False)]
        both = a["complete"] and b["complete"]
        pairs.append(dict(seed=seed, race=race, card=a["slot"], plain=b["slot"], both=both,
                          steps=b["steps"]-a["steps"] if both else None,
                          pages=b["pages"]-a["pages"] if both else None,
                          commands=b["commands"]-a["commands"] if both else None,
                          lookups=len(b["readings"])-len(a["readings"]) if both else None))
    matched = [p for p in pairs if p["both"]]
    saved = sum(p["steps"] for p in matched)
    kinds = {kind: [r["slot"] for r in results if r["kind"] == kind]
             for kind in ("self_detected", "blocked_then_verified", "blocked_unverified",
                          "attempt_despite_one", "no_post_unverified", "unexposed")}
    forecasts = dict(at_least_five_attempting=groups["race"]["duplicate_seats"] >= 5,
                     at_least_one_recovers=any(r["kind"] == "blocked_then_verified" and r["complete"]
                                               for r in results),
                     mean_at_least_four=saved >= 4*len(matched) if matched else None)
    return dict(total=aggregate(results), groups=groups, race_outcomes=kinds, pairs=pairs,
                matched=len(matched), saved=saved, mean=saved/len(matched) if matched else None,
                predictions=forecasts)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    rows = read()
    for index, row in enumerate(rows, 1):
        r = audit(index, row)
        print(index, r["kind"], r["intent"], r["readings"], r["posts"], r["claimed"],
              r["commands"], r["steps"], r["complete"])
    print(json.dumps(summarize(rows), indent=2))
