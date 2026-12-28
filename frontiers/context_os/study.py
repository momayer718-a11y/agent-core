"""Offline ablations for authorized, demand-paged context. No real users or models."""

import json
from collections import Counter
from dataclasses import replace
from functools import partial

from frontiers.context_os import Broker, Denied, Scope, Snapshot, Stale

FIELDS = ("task", "policy", "evidence", "verdict", "memo", "digest")
SIZES = (1024, 512, 2048, 256, 1024, 256)
ROUTES = (
    ("editor", ("task", "policy", "verdict", "memo")),
    ("blind", ("task", "policy")),
    ("evidence", ("task", "evidence")),
    ("review", ("task", "policy", "evidence", "verdict")),
)


def example(i, epoch=0, tenant="local"):
    changes = (
        int(epoch >= 4),
        int(epoch >= 3),
        0,
        int(epoch >= 2),
        int(epoch >= 2),
        int(epoch >= 2),
    )
    values = {
        k: f"{tenant}/{i}/{k}/{r}".ljust(n, ".")
        for k, n, r in zip(FIELDS, SIZES, changes, strict=True)
    }
    return Snapshot(tenant, str(i), values, {"memo": ("verdict",), "digest": ("memo",)})


def grant(role, fields, tenant="local", epoch=0):
    return Scope(tenant, role + "-1", role, epoch, frozenset(fields))


def stream(kind, n=100):
    for i in range(n):
        if kind == "no_reuse":
            role, fields = ROUTES[1]
            yield grant(role, fields), example(i), fields
        elif kind == "tight":
            role, fields = ROUTES[1]
            for _ in range(6):
                yield grant(role, fields), example(i), fields
        elif kind in ("shared", "churn"):
            for generation in range(6):
                doc = example(i, generation if kind == "churn" else 0)
                for role, fields in ROUTES:
                    # A second worker takes over after three rounds.
                    scope = grant(role, fields)
                    if generation >= 3:
                        scope = replace(scope, principal=role + "-2")
                    yield scope, doc, fields
        else:
            raise ValueError(kind)


def workload(kind, n=100):
    capacity = 1600 if kind == "tight" else 16384
    engines = {m: Broker(capacity, m) for m in Broker.MODES}
    for scope, doc, fields in stream(kind, n):
        oracle = {k: doc.values[k] for k in fields}
        for b in engines.values():
            lease = b.read(scope, doc, fields)
            if dict(lease.values) != oracle or not b.validate(lease, scope, doc):
                raise AssertionError("incorrect response")
    return {
        m: {
            "requests": b.stats["requests"],
            "source_bytes": b.stats["source_bytes"],
            "source_rounds": b.stats["source_rounds"],
            "lookups": b.stats["lookups"],
            "fragments": b.stats["lookups"] - b.stats["hits"],
            "delivered_bytes": b.stats["delivered_bytes"],
        }
        for m, b in engines.items()
    }


def boundaries(n=100):
    """Independent negative controls. Values never leave this synthetic fixture."""
    stats = Counter()
    b = Broker()
    owner = grant("original", FIELDS)
    blind = grant("blind", ("task", "policy", "digest", "memo"))
    for i in range(n):
        old = example(i)
        updated = example(i, epoch=2)
        revoked = replace(owner, epoch=1, allowed=frozenset({"task"}))
        # Baseline: a previously rendered answer is served by document ID.
        raw = dict(b.read(owner, old, FIELDS).values)
        stats["id_only_blind_pollution"] += int("verdict" in raw)
        # Baseline: direct allowlist has no knowledge of derivation.
        stats["allowlist_only_derived"] += int("digest" in blind.allowed)
        # The manifest is a trust boundary. Scrubbing the edge makes an
        # apparently public summary indistinguishable from ordinary input.
        incomplete = replace(old, sources={})
        stats["hidden_edge_negative_control"] += int(
            "digest" in dict(b.read(blind, incomplete, ("digest",)).values)
        )
        # Baseline: grants are only checked on a miss.
        stats["miss_only_revoked"] += int(
            "verdict" in raw and "verdict" not in revoked.allowed
        )
        # Baseline: same resource name, independent workspace.
        stats["unscoped_cross_tenant"] += int(
            raw["task"] != example(i, tenant="other").values["task"]
        )
        base = b.read(blind, old, ("task", "policy"))
        full = b.read(owner, old, ("verdict",))
        fresh = b.read(
            grant("blind", ("task", "policy"), tenant="other"),
            example(i, tenant="other"),
            ("task", "policy"),
        )
        stats["tenant_separated"] += int(fresh.values != base.values)
        stats["blind_current_after_verdict_change"] += int(
            b.validate(base, blind, updated)
        )
        if b.read(blind, updated, ("task", "policy")) != base:
            raise AssertionError("invisible verdict changed blind payload")
        for label, fn in (
            ("blind_derived_denied", partial(b.read, blind, old, ("digest",))),
            ("revoked_hit_denied", partial(b.read, revoked, old, ("verdict",))),
            ("revoked_pending_denied", partial(b.validate, full, revoked, old)),
            ("superseded_pending_stale", partial(b.validate, full, owner, updated)),
            (
                "handoff_stale",
                partial(b.validate, base, replace(blind, principal="new"), old),
            ),
        ):
            try:
                fn()
            except (Stale, Denied):
                stats[label] += 1
            else:
                raise AssertionError(label)
    return dict(stats)


def on_demand(need_percent=10, n=100):
    """A trusted first pass recognizes exactly when a second field is needed.

    For restart, the second request models a stateless worker and resends the first
    request, making eager reads preferable when many cases need more evidence.
    """
    tally = {}
    for policy in ("eager", "first_only", "resume", "restart"):
        b = Broker()
        scope = grant("analyst", ("task", "policy", "evidence"))
        decided = 0
        for i in range(n):
            doc = example(i)
            needs = i % 100 < need_percent
            values = {
                **doc.values,
                "task": ("?" if needs else "!") + doc.values["task"][1:],
            }
            doc = replace(doc, values=values)
            first = ("task", "policy")
            if policy == "eager":
                first += ("evidence",)
            result = dict(b.read(scope, doc, first).values)
            if result["task"].startswith("?") and "evidence" not in result:
                if policy == "first_only":
                    continue
                follow = first + ("evidence",) if policy == "restart" else ("evidence",)
                result.update(dict(b.read(scope, doc, follow).values))
            if needs and result.get("evidence") != values["evidence"]:
                raise AssertionError("insufficient")
            decided += 1
        tally[policy] = {
            "complete": decided,
            "delivered_bytes": b.stats["delivered_bytes"],
            "requests": b.stats["requests"],
            "source_bytes": b.stats["source_bytes"],
        }
    return tally


def report():
    return {
        "workloads": {k: workload(k) for k in ("shared", "churn", "no_reuse", "tight")},
        "boundaries": boundaries(),
        "demand": {str(p): on_demand(p) for p in (0, 10, 50, 75, 100)},
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
