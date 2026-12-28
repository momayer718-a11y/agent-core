"""One offline consultation at a time. Input and output are JSON lines. No actions."""
import itertools
import json
import sys

FIRST = {"stop": "", "single": "A", "twin": "AB", "label": "AT", "same": "AB",
         "tagged": "AT", "removed": "A", "cross": "AI", "reread": "AI",
         "lookup": "AI", "full": "AI"}
ORIGIN = {"A": "feed", "B": "feed", "T": "feed", "I": "commit", "J": "state"}
HISTORIES = tuple(itertools.product(range(3), repeat=4))


def require(test):
    if not test:
        raise ValueError("invalid evidence")


def integer(n):
    return type(n) is int and n >= 0


def scope_ok(scope):
    return type(scope) is list and len(scope) == 4 and all(map(integer, scope))


def projection(q, frame):
    # Missing source, missing slot and an explicitly closed empty slot are distinct.
    if frame is None:
        return {}
    require(frame.keys() == {"job", "scope", "badge", "closed"})
    require(integer(frame["job"]) and frame["job"] == q["job"])
    require(type(frame["badge"]) is str)   # Display only. Never a route credential.
    span = frame["scope"]
    require(scope_ok(span) and span[:3] == q["scope"][:3] and 1 <= span[3] <= 4)
    require(type(frame["closed"]) is list)
    out = {}
    for entry in frame["closed"]:
        require(type(entry) is list and len(entry) == 2)
        slot, value = entry
        require(integer(slot) and 1 <= slot <= span[3] and slot not in out)
        if value is None:
            out[slot] = 0
        else:
            require(integer(value) and value in (q["expected"], q["expected"]+1))
            out[slot] = 1 if value == q["expected"] else 2
    return out if span == q["scope"] else {}


def category(history):
    n = sum(v != 0 for v in history)
    if not n:
        return "zero"
    if n > 1:
        return "repeat"
    return "once" if 1 in history else "mismatch"


def answer(reason, basis="none", possible=None, worlds=None):
    decision = "unknown" if basis == "none" else ("use" if reason == "once" else "deny")
    return dict(decision=decision, reason=reason, basis=basis, possible=possible, worlds=worlds)


def assess(method, model, observed):
    if method in ("single", "twin", "label"):
        sheets = [rows for _, rows in observed]
        if any(len(rows) != 4 for rows in sheets):
            return answer("incomplete")
        if sheets[0] != sheets[-1]:
            return answer("disagree")
        return answer(category(sheets[0].values()), "guess")
    possible = set()
    worlds = 0
    for h in HISTORIES:
        bad = {ORIGIN[ch] for ch, cells in observed
               if any(h[i-1] != code for i, code in cells.items())}
        if model == "bounded" and len(bad) > 1:
            continue
        worlds += 1
        possible.add(category(h))
    if len(possible) == 1:
        return answer(next(iter(possible)), "conditional", sorted(possible), worlds)
    why = "unbounded" if model == "open" else ("ambiguous" if possible else "conflict")
    return answer(why, possible=sorted(possible), worlds=worlds)


def consult(start, fetch):
    """fetch(tick, channels) returns a single authorized frame or an access failure."""
    require(start.keys() == {"method", "query", "model"})
    method, q, model = start["method"], start["query"], start["model"]
    require(model in ("bounded", "open") and method in FIRST)
    require(q.keys() == {"job", "scope", "expected"})
    require(integer(q["job"]) and integer(q["expected"]))
    require(scope_ok(q["scope"]) and q["scope"][2:] == [1, 4])
    if not FIRST[method]:
        return answer("policy")
    observations = []
    channels = list(FIRST[method])
    for tick in (0, 1):
        reply = fetch(tick, channels)
        require(integer(reply["at"]) and reply["at"] == tick)
        if reply["before"] in ("denied", "changed"):
            require(reply.keys() == {"at", "before"})
            return answer(reply["before"])
        require(reply.keys() == {"at", "before", "data", "after"} and reply["before"] == "ok")
        if reply["after"] in ("denied", "changed"):
            return answer(reply["after"])
        require(reply["after"] == "ok" and reply["data"].keys() == set(channels))
        observations.extend((ch, projection(q, reply["data"][ch])) for ch in channels)
        result = assess(method, model, observations)
        follow = method == "full" or (method in ("reread", "lookup") and result["reason"] == "ambiguous")
        if tick == 1 or not follow:
            return result
        channels = ["I" if method == "reread" else "J"]


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def parse(line):
    return json.loads(line, object_pairs_hook=unique)


def read_frame(tick, channels):
    print(json.dumps({"at": tick, "read": channels}), flush=True)
    return parse(sys.stdin.readline())


def guard(event, args):
    if event == "open" or event.startswith(("os.", "socket.", "subprocess.", "shutil.")):
        raise RuntimeError("unexpected I/O")


if __name__ == "__main__":
    sys.addaudithook(guard)
    for line in sys.stdin:
        try:
            result = consult(parse(line), read_frame)
        except (ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError):
            result = answer("invalid")
        print(json.dumps(result), flush=True)
