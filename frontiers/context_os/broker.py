"""Authorize the requested projection before consulting any shared resident page.

The caller is a trusted host with a current source manifest and current grant.
Only the projected values go to the worker. No inference or provider calls.
"""

from collections import Counter, OrderedDict
from collections.abc import Mapping
from dataclasses import dataclass, field
from threading import RLock
from types import MappingProxyType

from agent_core import sha


class Denied(Exception):
    """Missing, inaccessible or untraceable field."""


class Stale(Exception):
    """An old projection may no longer justify a new decision."""


@dataclass(frozen=True)
class Scope:
    tenant: str
    principal: str
    purpose: str
    epoch: int
    allowed: frozenset[str]

    def __post_init__(self):
        if (
            type(self.epoch) is not int
            or self.epoch < 0
            or not all(
                isinstance(v, str) and v.strip()
                for v in (self.tenant, self.principal, self.purpose)
            )
        ):
            raise ValueError("invalid host grant")
        object.__setattr__(self, "allowed", frozenset(self.allowed))


@dataclass(frozen=True)
class Snapshot:
    tenant: str
    resource: str
    values: Mapping[str, str]
    sources: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    versions: Mapping[str, str] = field(init=False, repr=False)
    lengths: Mapping[str, int] = field(init=False, repr=False)

    def __post_init__(self):
        values = dict(self.values)
        edges = {k: tuple(v) for k, v in self.sources.items()}
        if not self.tenant or not self.resource or not set(edges) <= values.keys():
            raise ValueError("invalid source")
        if any(
            not isinstance(k, str) or not k or not isinstance(v, str)
            for k, v in values.items()
        ):
            raise ValueError("expected named text fields")
        versions = {k: sha((v, edges.get(k, ()))) for k, v in values.items()}
        object.__setattr__(self, "values", MappingProxyType(values))
        object.__setattr__(self, "sources", MappingProxyType(edges))
        object.__setattr__(self, "versions", MappingProxyType(versions))
        object.__setattr__(
            self,
            "lengths",
            MappingProxyType({k: len(v.encode()) for k, v in values.items()}),
        )


@dataclass(frozen=True)
class Lease:
    values: tuple[tuple[str, str], ...]
    stamp: str


def projection(scope, doc, names):
    """Return requested names, bound read set and non-authorizing freshness stamp."""
    names = tuple(sorted(set(names)))
    if scope.tenant != doc.tenant or not names:
        raise Denied("unavailable")
    done = set()
    visiting = set()

    def visit(key):
        if key in visiting or key not in scope.allowed or key not in doc.values:
            raise Denied("unavailable")
        if key in done:
            return
        visiting.add(key)
        for dependency in doc.sources.get(key, ()):
            visit(dependency)
        visiting.remove(key)
        done.add(key)

    for k in names:
        visit(k)
    deps = tuple((k, doc.versions[k]) for k in sorted(done))
    stamp = sha(
        (
            doc.tenant,
            doc.resource,
            scope.principal,
            scope.purpose,
            scope.epoch,
            names,
            deps,
        )
    )
    return names, stamp


class Broker:
    """A per-tenant byte budget with LRU replacement. Data is synthetic.

    Capacity counts UTF-8 payload and a fixed modeled 64 bytes per entry,
    not Python object sizes. The source manifest is outside the cache.
    """

    MODES = ("stream", "whole", "private", "view", "columns", "packed")

    def __init__(self, capacity=16384, mode="columns"):
        if mode not in self.MODES or type(capacity) is not int or capacity < 0:
            raise ValueError("invalid cache")
        self.capacity = capacity
        self.mode = mode
        self.stats = Counter()
        self._lru = {}
        self._bytes = Counter()
        self._lock = RLock()

    def _load(self, scope, doc, names):
        signature = tuple((k, doc.versions[k]) for k in names)
        key = (doc.resource, signature)
        if self.mode == "private":
            key += (scope.principal, scope.purpose, scope.epoch)
        store = self._lru.setdefault(doc.tenant, OrderedDict())
        self.stats["lookups"] += 1
        if key in store:
            self.stats["hits"] += 1
            store.move_to_end(key)
            return store[key][0], False
        values = {k: doc.values[k] for k in names}
        size = sum(len(text.encode()) for text in values.values())
        self.stats["source_bytes"] += size
        size += 64
        if self.mode != "stream" and size <= self.capacity:
            while self._bytes[doc.tenant] + size > self.capacity:
                _, (_, weight) = store.popitem(last=False)
                self._bytes[doc.tenant] -= weight
                self.stats["evictions"] += 1
            store[key] = (values, size)
            self._bytes[doc.tenant] += size
        return values, True

    def read(self, scope, doc, names):
        with self._lock:
            self.stats["requests"] += 1
            try:
                names, stamp = projection(scope, doc, names)
            except Denied:
                self.stats["denied"] += 1
                raise
            # If fragment headers alone would evict part of this request,
            # coalesce exactly this authorized projection into one page.
            packed = False
            if self.mode == "packed":
                raw = sum(doc.lengths[k] for k in names)
                packed = raw + 64 <= self.capacity < raw + 64 * len(names)
            if self.mode in ("columns", "packed") and not packed:
                groups = [(k,) for k in names]
            elif self.mode == "whole":
                groups = [tuple(sorted(doc.values))]
            else:
                groups = [names]
            source = False
            values = {}
            for group in groups:
                page, miss = self._load(scope, doc, group)
                source |= miss
                values.update(page)
            # A storage adapter may fetch all missing fields of one request
            # together. Report both logical requests and fetched fragments.
            self.stats["source_rounds"] += int(source)
            ordered = tuple((k, values[k]) for k in names)
            self.stats["delivered_bytes"] += sum(len(v.encode()) for _, v in ordered)
            return Lease(ordered, stamp)

    def validate(self, lease, scope, doc):
        names, stamp = projection(scope, doc, (k for k, _ in lease.values))
        if (
            stamp != lease.stamp
            or tuple((k, doc.values[k]) for k in names) != lease.values
        ):
            raise Stale("scope or dependency changed")
        return True
