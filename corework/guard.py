"""Pre-request warnings from normal telemetry. No outcomes, actions or permissions."""

import itertools
from collections import Counter
from copy import deepcopy

from .asof import snapshot
from .cadence import overdue
from .contract import fields, fingerprint, identifier, require
from .envelope import bounds, breaches
from .exposure import affected
from .lookahead import diverge
from .residue import predict


def advice(**data):
    return {"advisory": True, "execution_authorized": False, **data}


def tick(t):
    require(type(t) is int and 0 <= t < 2**63, "expected a nonnegative clock tick")
    return t


def _ids(xs):
    require(type(xs) is list and xs, "expected at least one name")
    found = set(map(identifier, xs))
    require(len(xs) == len(found), "duplicate name")
    return found


def _training(frames, automatic):
    require(type(frames) is list and len(frames) >= 3, "need at least three reference frames")
    last, gap, names = -1, 0, None
    for i, frame in enumerate(frames):
        fields(frame, "tick", "values", *(["query"] if automatic else []))
        now = tick(frame["tick"])
        require(now > last, "reference clock must increase")
        if i:
            gap = max(gap, now - last)
        last = now
        values = frame["values"]
        require(type(values) is dict and 0 < len(values) <= 128, "need 1..128 readings")
        if names is None:
            names = set(map(identifier, values))
        require(values.keys() == names, "incomplete reference frame")
        for value in values.values():
            require(type(value) is int and -(2**63) <= value < 2**63, "invalid reading")
        if automatic:
            if i:
                identifier(frame["query"])
            else:
                require(frame["query"] is None, "initial frame must precede requests")
    return names, gap


def _associate(frames, names):
    """Assign a channel only on strict separation, at least twice per request.

    A large jump is an association under the recorded workload. This is not
    evidence of direction of causation or of exhaustive coverage.
    """
    counts = Counter(f["query"] for f in frames[1:])
    require(
        len(counts) >= 2 and min(counts.values()) >= 2,
        "need two uses per request and a contrast",
    )
    groups = {q: [] for q in sorted(counts)}
    for source in sorted(names):
        lo, hi = {}, {}
        for left, right in itertools.pairwise(frames):
            q = right["query"]
            delta = abs(right["values"][source] - left["values"][source])
            lo[q] = min(lo.get(q, delta), delta)
            hi[q] = max(hi.get(q, delta), delta)
        winner = max(lo, key=lo.get)
        if lo[winner] > max(v for q, v in hi.items() if q != winner):
            groups[winner].append(source)
    return groups


def profile(reference):
    """Derive a view for inspection. Readers always recompute from the reference."""
    require(type(reference) is dict, "expected reference samples")
    automatic = "ways" not in reference
    fields(reference, "samples", *([] if automatic else ["groups", "ways", "targets"]))
    frames = reference["samples"]
    names, gap = _training(frames, automatic)
    if automatic:
        groups = _associate(frames, names)
        ways = {q: [] for q in groups}
        targets = sorted(groups)
    else:
        ways = deepcopy(reference["ways"])
        affected(ways, [])
        targets = sorted(_ids(reference["targets"]))
        require(set(targets) <= ways.keys(), "unknown target")
        given = reference["groups"]
        leaves = {k for k in ways if not ways[k]}
        require(
            type(given) is dict and given.keys() == leaves, "specify exactly the leaf groups"
        )
        groups = {g: sorted(_ids(given[g])) for g in sorted(leaves)}
        require(all(set(xs) <= names for xs in groups.values()), "unknown reference channel")
    require(len(groups) <= 256, "too many groups")
    limits = {}
    used = set()
    for g, keys in groups.items():
        require(len(keys) <= 32, "at most 32 channels per group")
        used.update(keys)
        limits[g] = bounds([{k: f["values"][k] for k in keys} for f in frames]) if keys else []
    return advice(
        schema="watch-1",
        reference=fingerprint(reference),
        method="observed" if automatic else "declared",
        targets=targets,
        groups=groups,
        ways=ways,
        max_gap=gap,
        channels=sorted(names),
        unassigned=sorted(names - used),
        ranges=limits,
    )


class Guard:
    """Compile a reference once, then ask about a prefix without revealing a query."""

    def __init__(self, reference):
        self._info = profile(reference)
        self._limits = dict.fromkeys(self._info["channels"], self._info["max_gap"])

    @property
    def info(self):
        return deepcopy(self._info)

    def scan(self, records, before, *, extra=(), stopped=()):
        """No outcome, pending request or incident label enters the detector."""
        tick(before)
        latest = snapshot(records, before)
        for row in records:
            require(row["source"] in self._limits, "undeclared channel")
            tick(row["tick"])
            tick(row["seen"])
            require(-(2**63) <= row["value"] < 2**63, "invalid reading")
        due = overdue(self._limits, {k: [v["tick"]] for k, v in latest.items()}, before)
        stale = set(due["late"]) | set(due["unknown"])
        info = self._info
        ways = info["ways"]
        problems, uncertain, details = set(), set(), {}
        for node, keys in info["groups"].items():
            missing = sorted(stale.intersection(keys))
            if not keys:
                uncertain.add(node)
                details[node] = {"kind": "unassigned", "signals": []}
            elif missing:
                uncertain.add(node)
                details[node] = {"kind": "unavailable", "signals": missing}
            elif len({latest[k]["tick"] for k in keys}) > 1:
                uncertain.add(node)
                details[node] = {"kind": "mixed", "signals": keys.copy()}
            else:
                gaps = breaches(info["ranges"][node], {k: latest[k]["value"] for k in keys})
                if gaps:
                    problems.add(node)
                    details[node] = {
                        "kind": "outside",
                        "signals": sorted({k for pair in gaps for k in pair}),
                        "violations": gaps,
                    }

        bad = set(affected(ways, sorted(problems))) if problems else set()
        blocked = set(affected(ways, sorted(problems | uncertain))) if uncertain else bad
        stopped = set(map(identifier, stopped))
        targets = sorted(set(info["targets"]) | set(map(identifier, extra)) | stopped)
        rows, causes = [], {}
        for q in targets:
            signals = set()
            if q in stopped:
                state, reason = "hold", "这项旧建议已有相反反馈，请另行复核。"
            elif q not in info["targets"]:
                state, reason = "unknown", "常态样本没有覆盖这项请求。"
            elif q in blocked:
                stack, seen, leaves = [q], set(), []
                while stack:
                    here = stack.pop()
                    if here in seen:
                        continue
                    seen.add(here)
                    if here in details:
                        leaves.append(here)
                        signals.update(details[here]["signals"])
                    # Follow only paths that prevent this target from using an alternative.
                    stack.extend(k for group in ways[here] for k in group if k in blocked)
                causes[q] = sorted(leaves)
                if q in bad:
                    state, reason = "hold", "各条依据都有读数或读数之差超出常态。"
                else:
                    state, reason = "unknown", "无法确定关联，或读数缺失、过旧、不同步。"
            else:
                state, reason = "pass", "仍有一组依据完整且在已见范围内。"
            rows.append(
                {"query": q, "state": state, "signals": sorted(signals), "reason": reason}
            )
        return advice(
            reference=info["reference"],
            before=before,
            rows=rows,
            causes=causes,
            details=details,
            latest=latest,
            late=due["late"],
            missing=due["unknown"],
        )


def horizon(case):
    """Separate what is guaranteed by a supplied machine from observed agreement."""
    fields(case, "model", "starts", "history")
    model = case["model"]
    require(type(model) is dict and model, "expected a state table")
    first = next(iter(model.values()))
    require(type(first) is dict and first, "expected a request table")
    states = predict(model, case["starts"], case["history"], next(iter(first)))["states"]
    word = diverge(model, states) if states else None
    return advice(
        conditional_on_model=True,
        compatible=bool(states),
        states=states,
        word=word,
        agreed_steps=len(word) - 1 if word else None,
        all_future_agree=bool(states) and word is None,
    )
