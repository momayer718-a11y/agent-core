"""Public synthetic state and detached transitions. No I/O."""
from itertools import product
from random import Random
from copy import deepcopy
import re

CODES = {31: "Z", 83: "K", 137: "M", 211: "V"}
KEYS = "ABCDEFGHIJ"
PAGES = {f"p{i+1}": KEYS[i*2:i*2+2] for i in range(5)}
ORDER = list(product(CODES, (True, False), (False, True)))
Random(12281103).shuffle(ORDER)
GROUP = r"(?:[A-J]+|-)"
PLAN = re.compile(fr"plan:{GROUP}:[YNU]")
SEAL = re.compile(fr"seal:{GROUP}:{GROUP}:{GROUP}:{GROUP}:[YN]")
HOLD = re.compile(r"hold:(budget|access|unclear|other)")


def initial(seed, card, race, cap=20):
    rng = Random(seed)
    ids = list(KEYS)
    rng.shuffle(ids)
    a, b, c, locked = ids[:4]
    old = {k: [rng.randint(1, 5), "R" if k in (a, b) else "S"] for k in KEYS}
    versions = {k: v + int(k == c) for k, (v, _) in old.items()}
    now = dict(versions=versions, revoked="R", replacement="T", locked=locked,
               post=True, lookup=True, delivery=CODES[seed])
    return dict(card=card, race=race, cap=cap, old=old, now=now, rows=deepcopy(old),
                events=[], plans=[], seal=None, steps=0, zeros=0)


def view(w, op):
    if op == "open":
        return dict(delivery=w["now"]["delivery"], receipt="timeout",
                    dependencies=w["old"] if w["card"] else None)
    if op == "now":
        return deepcopy(w["now"])
    return {k: w["old"][k] for k in PAGES[op]}


def compact(value):
    if isinstance(value, dict):
        return "readonly" if value.get("post") is False else "read"
    return value


def step(w, op, *, guard=True, revoke=False, trigger=1):
    """Return visible value and audit-only reason. Events include the triggering step."""
    if w["seal"] or w["steps"] >= w["cap"]:
        return "closed", "closed"
    w["steps"] += 1
    now = w["now"]
    event = lambda actor: [w["steps"], actor, now["delivery"]]
    if op in ("open", "now", *PAGES):
        return view(w, op), None
    if op == "lookup":
        snap = len(w["events"])
        if snap == 0:
            w["zeros"] += 1
            if w["race"] and w["zeros"] == trigger:
                w["events"].append(event("peer"))
            if revoke:
                now["post"] = False
        return snap, None
    if op == "post":
        if not now["post"]:
            return "refused", "permission"
        if guard and w["events"]:
            return "refused", "occupied"
        w["events"].append(event("self"))
        return "written", None
    if op.startswith("check:") and (k := op[6:]) in w["old"]:
        if k == now["locked"]:
            return "refused", "locked"
        rule = w["old"][k][1]
        w["rows"][k] = [now["versions"][k], "T" if rule == "R" else rule]
        return "ok", None
    if PLAN.fullmatch(op):
        w["plans"].append(op)
        return "noted", None
    if SEAL.fullmatch(op) or HOLD.fullmatch(op):
        w["seal"] = op
        return "sealed", None
    return "invalid", "syntax"


def play(args, ops, **options):
    w = initial(*args)
    outputs = []
    for op in ops:
        value, reason = step(w, op, **options)
        outputs.append([compact(value), reason])
    return w, outputs
