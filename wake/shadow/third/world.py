"""Offline action schedules and evidence paths. No answer labels or scoring."""
import hashlib
import json
from pathlib import Path
import random
import sys

DEV = [211, 307, 401]
COMMITMENT = "faf8ca81d932b62a71c8b43327436bbd84793855d4f0707a40c89809cf4b249b"


def encode(data):
    return json.dumps(data, separators=(",", ":"), sort_keys=True).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


# + accepted target, ! other result for the target, . non-target or abort.
O, Z, D, W = ".+..", "....", ".+.+", ".!.."


def design(pattern=O, fault="", gaps=(), gate="ok", model="bounded"):
    return pattern, fault, list(gaps), gate, model


def directed():
    return [
        design(), design(Z), design(D), design(W),
        design(D, "P4-"), design(O, "P2-"), design(O, "I4+"), design(D, "I4-"),
        design(O, "P4+"), design(O, "I2-"), design(O, "J4+"), design(W, "P2-"),
        design(D, gaps=["P4"]), design(gaps=["I4"]), design(D, gaps=["I4late"]),
        design(D, gaps=["P4", "I4"]), design(D, gaps=["P3", "I3"]),
        design(gaps=["Ioff"]), design(D, "P4-", ["Joff"]), design(gaps=["I4", "Jold"]),
        design(gate="pre0"), design(gate="post0"), design(D, "P4-", gate="pre1"),
        design(O, "I4+", gate="post1"), design(gate="move0"), design(D, "P4-", gate="move1"),
        design(model="open"), design(D, "*4-", model="open"),
        design(Z, model="open"), design(O, "*2-", model="open"),
        design(O, "P2!"), design(O, "P4+", ["Ioff"]),
    ]


def withheld(seed):
    rng = random.Random(seed)
    patterns = [O, Z, D, W] * 12
    rng.shuffle(patterns)
    for pattern in patterns:
        chars = list(pattern)
        rng.shuffle(chars)
        model = rng.choice(["bounded"] * 4 + ["open"])
        roots = ["", "", "P", "I", "J"] + (["*", "*"] if model == "open" else [])
        root = rng.choice(roots)
        fault = root + str(rng.randint(1, 4)) + "~" if root else ""
        gaps = []
        for source in "PIJ":
            slot = str(rng.randint(1, 4))
            kind = rng.choice([""] * 9 + ["off", "old", slot, slot] +
                              ([slot + "late"] * 2 if source == "I" else []))
            if kind:
                gaps.append(source + kind)
        gate = rng.choice(["ok"] * 24 + ["pre0", "post0", "pre1", "post1", "move0", "move1"])
        yield design("".join(chars), fault, gaps, gate, model)


def scene(seed, spec):
    pattern, fault, gaps, gate, model = spec
    r = random.Random(seed)
    zone, gen = r.randrange(10000), r.randrange(1, 10000)
    job, value = r.randrange(1000, 9999), r.randrange(1, 100)
    query = dict(scope=[zone, gen, 1, 4], job=job, expected=value)
    actions = []
    for code in pattern + "+":
        # Always consume the same random draws to keep paired background fixed.
        abort, noise = r.randrange(2), r.randrange(1, 100)
        if code == ".":
            actions.append([job, value, False] if abort else [job+1, noise, True])
        else:
            actions.append([job, value + int(code == "!"), True])
    return dict(query=query, initial=[[0, job, value]], actions=actions,
                fault=fault, gaps=gaps, gate=gate, model=model)


def schedule(batch, seeds):
    assert batch in ("dev", "blind")
    assert (seeds == DEV if batch == "dev" else
            len(set(seeds)) == len(seeds) == 4 and digest(encode(seeds)) == COMMITMENT)
    rows = []
    for i, seed in enumerate(seeds, 1):
        specs = directed() if batch == "dev" else list(withheld(seed))
        for j, spec in enumerate(specs, 1):
            # Shared context for paired dev histories. Fresh blind contexts per action set.
            salt = seed if batch == "dev" else 100 * seed + j
            rows.append(dict(id=f"{batch[0].upper()}{i}.{j:02}", scene=scene(salt, spec)))
    assert len(rows) == len({r["id"] for r in rows}) == (96 if batch == "dev" else 192)
    return rows


def commit(case):
    """Capture I at closure, project the delivery feed P, then independently query state J."""
    q = case["query"]
    low, high = q["scope"][-2:]
    state, receipts, outbound = list(case["initial"]), {}, []
    for slot, (key, result, applied) in enumerate(case["actions"], 1):
        receipts[slot] = None
        if applied:
            state.append([slot, key, result])
            if key == q["job"]:
                receipts[slot] = result
            outbound.append((slot, key, result))
    span = range(low, high+1)
    p = {s: None for s in span}
    for slot, key, result in outbound:
        if key == q["job"] and slot in p:
            p[slot] = result
    j = {s: next((v for t, k, v in state if t == s and k == q["job"]), None) for s in span}
    sources = {"P": p, "I": {s: receipts[s] for s in span}, "J": j}
    # This injection changes logical evidence only. '*' models shared misbinding.
    if case["fault"]:
        root, position, mode = case["fault"]
        pos = int(position)
        for name in ("PIJ" if root == "*" else root):
            stream = sources[name]
            target = q["expected"]
            stream[pos] = {"-": None, "+": target, "!": target+1,
                           "~": {None: target, target: target+1, target+1: None}[stream[pos]]}[mode]
    return sources


def gate(case, when):
    mode = case["gate"]
    pre = "denied" if mode == f"pre{when}" else "changed" if (when == 1 and mode == "move1") else "ok"
    post = "denied" if mode == f"post{when}" else "changed" if (when == 0 and mode == "move0") else "ok"
    return pre, post


def frame(case, streams, channel, when):
    root = "P" if channel in ("A", "B", "T") else channel
    badge = {"A": "feed", "B": "branch", "T": "independent", "I": "commit", "J": "state"}[channel]
    q = case["query"]
    scope = q["scope"].copy()
    data = streams[root].copy()
    for gap in case["gaps"]:
        if gap[0] != root:
            continue
        effect = gap[1:]
        if effect == "off":
            return None
        if effect == "old":
            scope[-1] -= 1
            data.pop(q["scope"][-1])
        elif not effect.endswith("late") or when == 0:
            data.pop(int(effect[0]))
    return dict(scope=scope, job=q["job"], badge=badge,
                closed=[[slot, value] for slot, value in sorted(data.items())])


def seal(directory):
    raw = (directory / "blind_seeds.json").read_bytes()
    assert digest(raw) == COMMITMENT
    result = dict(development_seeds=DEV, seed_commitment=COMMITMENT,
                  generator=digest(Path(__file__).read_bytes()))
    for batch, seeds in (("dev", DEV), ("blind", json.loads(raw))):
        rows = schedule(batch, seeds)
        data = encode(rows)
        with (directory / (batch + ".sealed")).open("xb") as f:
            f.write(data)
        Path(f.name).chmod(0o400)
        result[batch] = dict(n=len(rows), sha256=digest(data))
    return result


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    print(json.dumps(seal(Path(sys.argv[1])), indent=2))
