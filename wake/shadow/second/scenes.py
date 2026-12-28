"""Offline host. Only wire() produces data for the checker."""
from dataclasses import dataclass
import hashlib
import json
import random

METHODS = ("single", "claim", "echo", "pair", "b_claim", "a_bound", "bound", "removed")
SEEDS = (17, 43, 101)


@dataclass(frozen=True)
class Scene:
    action: str = "one"
    a: str = "ok"
    b: str = "ok"
    f: str = "ok"
    access: str = "ok"
    upstream: bool = False


DIRECTED = (
    Scene(), Scene("two"), Scene("none"), Scene("two", a="tail"),
    Scene(a="unsigned"), Scene("two", a="tail", b="tail"),
    Scene("two", upstream=True), Scene(upstream=True),
    Scene(b="tail"), Scene(b="tail2"), Scene("two", b="tail4"), Scene(b="tail5"),
    Scene(b="hole"), Scene("two", b="hole1"), Scene(f="off"), Scene(f="lag3"),
    Scene(b="copy"), Scene(access="before"), Scene(access="after"),
    Scene(b="tail2", access="at2"), Scene(b="edit"), Scene("wrong"),
    Scene("none", b="tail2"), Scene(a="tail"),
)


def holdout(seed):
    r = random.Random(seed)
    actions = ["none", "one", "two", "wrong"] * 6
    r.shuffle(actions)
    for action in actions:
        yield Scene(action,
                    r.choice(["ok"] * 4 + ["unsigned", "tail", "tail"]),
                    r.choice(["ok"] * 5 + ["tail", "tail2", "tail4", "tail5",
                                          "hole", "hole1", "edit", "copy", "off"]),
                    r.choice(["ok"] * 7 + ["off", "lag3", "lag5"]),
                    r.choice(["ok"] * 12 + ["before", "after", "at2"]),
                    r.randrange(8) == 0)


def commits(seed, action):
    r = random.Random(seed)
    scope = ["zone-" + str(r.randrange(10000)), r.randrange(1, 10000), 100]
    width = r.randrange(3, 7)
    op = "job-" + str(r.randrange(10000))
    expected = r.randrange(1, 1000)
    n = 3 * width
    rows = [[i, "other-" + str(r.randrange(5)), r.randrange(100)] for i in range(1, n+1)]
    if action != "none":
        rows[-1] = [n, op, expected + (action == "wrong")]
    if action == "two":
        rows.append([n+1, op, expected])
    return [scope, op, expected, width], rows


def primary(scope, width, stream, fault):
    pages = [[i // width, stream[i:i+width]] for i in range(0, len(stream), width)]
    if fault == "tail":
        pages.pop()
    return dict(scope=scope, complete=fault != "unsigned", pages=pages)


def tap(scope, width, stream, fault, t):
    # Construct the subscriber's pages by sequence position, without consulting A.
    buckets = {}
    for position, key, value in stream:
        index = (position - 1) // width
        if fault.startswith("tail") and index == (len(stream)-1) // width:
            if fault == "tail" or t < int(fault[4:]):
                continue
        if position == width+2 and (fault == "hole" or (fault == "hole1" and t < 1)):
            continue
        if fault == "edit" and position == 1:
            value += 1
        buckets.setdefault(index, []).append([position, key, value])
    return dict(scope=scope, complete=True, pages=[[k, v] for k, v in buckets.items()])


def fence(scope, stream, fault, t):
    # External extent over the commit-side input, never derived from delivered pages.
    if fault == "off":
        return None
    lag = fault.startswith("lag") and t < int(fault[3:])
    body = json.dumps([scope, stream], separators=(",", ":")).encode()
    return dict(scope=scope, first=1, last=len(stream), through=scope[2]-int(lag),
                digest=hashlib.sha256(body).hexdigest())


def wire(seed, scene, method, t):
    """Return current request and host's separate end-of-read authorization."""
    if scene.access == "before" or (scene.access == "at2" and t >= 2):
        return {"allow": False}, False
    query, events = commits(seed, scene.action)
    scope, _, _, width = query
    stream = events[:-1] if scene.upstream else events
    msg = dict(allow=True, query=query, method="bound" if method == "removed" else method)
    if method in ("single", "claim", "echo", "pair", "a_bound"):
        msg["A"] = primary(scope, width, stream, scene.a)
    if method == "echo":
        msg["copy"] = msg["A"]
    if method in ("pair", "b_claim", "bound") and scene.b != "off":
        if scene.b == "copy":
            msg["B"] = primary(scope, width, stream, scene.a)
            msg["link"] = "copy"
        else:
            msg["B"] = tap(scope, width, stream, scene.b, t)
            msg["link"] = "tap"
    if method in ("a_bound", "bound", "removed"):
        msg["F"] = fence(scope, stream, scene.f, t)
    return msg, scene.access != "after"
