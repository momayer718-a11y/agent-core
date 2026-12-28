"""Factorized Boolean materialization, lazy explanations and conditional plans.

Each bit is an explicitly allowed world. Joins intersect masks, alternatives
union them. The two signs are separate atoms. Absence is never negation.
"""

from collections import defaultdict
from copy import copy
from dataclasses import dataclass
from heapq import heapify, heappop, heappush


@dataclass(frozen=True)
class Fact:
    key: str
    atom: str
    worlds: tuple[str, ...] | None = None


@dataclass(frozen=True)
class Rule:
    head: str
    body: tuple[str, ...]


class SupportLimit(Exception):
    """Stop instead of treating a truncated explanation as complete."""


def _opposite(atom):
    return atom[1:] if atom.startswith("!") else "!" + atom


def _valid(x):
    return isinstance(x, str) and bool(x.strip())


def _atom(x):
    if not _valid(x) or not _valid(x.removeprefix("!")) or x.startswith("!!"):
        raise ValueError("invalid signed atom")
    return x


def _components(names, rules):
    """Iterative Kosaraju. Component IDs are in dependency order."""
    out = {a: set() for a in names}
    rev = {a: set() for a in names}
    for r in rules:
        for a in r.body:
            out[a].add(r.head)
            rev[r.head].add(a)
    seen = set()
    order = []
    for root in sorted(names):
        stack = [(root, False)]
        while stack:
            a, done = stack.pop()
            if done:
                order.append(a)
            elif a not in seen:
                seen.add(a)
                stack.append((a, True))
                stack.extend((b, False) for b in sorted(out[a]))
    ids = {}
    groups = []
    for root in reversed(order):
        if root in ids:
            continue
        group = []
        stack = [root]
        while stack:
            a = stack.pop()
            if a in ids:
                continue
            ids[a] = len(groups)
            group.append(a)
            stack.extend(rev[a])
        groups.append(tuple(sorted(group)))
    followers = {a: {ids[b] for b in out[a] if ids[b] != ids[a]} for a in names}
    return ids, groups, followers


def _insert(family, candidate, limit):
    """Maintain an inclusion-minimal antichain of alternatives."""
    if any(v <= candidate for v in family):
        return False
    family.difference_update([v for v in family if candidate < v])
    family.add(candidate)
    if len(family) > limit:
        raise SupportLimit(f"alternative limit {limit} exceeded")
    return True


class Engine:
    """Static fact identities and positive rules. Only activations can change.

    The host decides which evidence may be used and what each world means.
    Treat each fact key as an immutable observation at a particular revision.
    """

    def __init__(self, facts, rules, worlds=("default",), limit=256):
        if isinstance(worlds, str):
            raise TypeError("expected world names")
        self.worlds = tuple(worlds)
        if (
            not self.worlds
            or not all(map(_valid, self.worlds))
            or len(set(self.worlds)) != len(self.worlds)
        ):
            raise ValueError("need unique, nonempty world names")
        if type(limit) is not int or limit < 1:
            raise ValueError("positive limit required")
        self.limit = limit
        self.bits = {w: 1 << i for i, w in enumerate(self.worlds)}
        self.all_mask = (1 << len(self.worlds)) - 1
        self.catalog = {}
        self.by_atom = defaultdict(list)
        names = set()
        for f in facts:
            if not _valid(f.key) or f.key in self.catalog:
                raise ValueError("need unique fact key")
            scope = self.worlds if f.worlds is None else f.worlds
            if (
                isinstance(scope, str)
                or not scope
                or not set(scope) <= self.bits.keys()
            ):
                raise ValueError("bad world scope")
            mask = sum(self.bits[w] for w in set(scope))
            self.catalog[f.key] = (_atom(f.atom), mask)
            self.by_atom[f.atom].append(f.key)
            names.add(f.atom)
        self.rules = defaultdict(list)
        normalized = []
        for r in rules:
            if not r.body or isinstance(r.body, str):
                raise ValueError("nonempty conjunction required")
            head = _atom(r.head)
            body = tuple(map(_atom, r.body))
            self.rules[head].append(body)
            names.update(body)
            names.add(head)
            normalized.append(Rule(head, body))
        self.ids, self.groups, self.followers = _components(names, normalized)
        self.active = set()
        self.truth = {a: 0 for a in names}
        self.epoch = 0

    def update(self, add=(), remove=()):
        """Validate the entire delta before changing any source."""
        if isinstance(add, str) or isinstance(remove, str):
            raise TypeError("pass a collection of keys")
        add, remove = set(add), set(remove)
        if add & remove or not (add | remove) <= self.catalog.keys():
            raise ValueError("inconsistent or unknown evidence")
        updated = (self.active - remove) | add
        delta = self.active ^ updated
        self.active = updated
        self.epoch += int(bool(delta))
        dirty = {self.ids[self.catalog[k][0]] for k in delta}
        changed = set()
        visited = checks = 0
        # A dirty cycle restarts from facts + unaffected predecessor values.
        # In particular an ungrounded pair of rules cannot support itself.

        heap = list(dirty)
        heapify(heap)
        while heap:
            component = heappop(heap)
            atoms = self.groups[component]
            visited += len(atoms)
            before = {a: self.truth[a] for a in atoms}
            for a in atoms:
                self.truth[a] = 0
                for k in self.by_atom[a]:
                    if k in self.active:
                        self.truth[a] |= self.catalog[k][1]
            while True:
                advanced = False
                for a in atoms:
                    for body in self.rules[a]:
                        checks += 1
                        value = self.all_mask
                        for b in body:
                            value &= self.truth[b]
                        if value & ~self.truth[a]:
                            self.truth[a] |= value
                            advanced = True
                if not advanced:
                    break
            for a in atoms:
                if self.truth[a] != before[a]:
                    changed.add(a)
                    for nxt in self.followers[a] - dirty:
                        dirty.add(nxt)
                        heappush(heap, nxt)
        return {
            "epoch": self.epoch,
            "changed": sorted(changed),
            "visited": visited,
            "rule_checks": checks,
        }

    def status(self, atom, world):
        """Raw signed truth of one atom. No implied permission."""
        bit = self.bits[world]
        positive = bool(self.truth.get(_atom(atom), 0) & bit)
        negative = bool(self.truth.get(_opposite(atom), 0) & bit)
        return ("unknown", "supported", "refuted", "conflict")[positive + 2 * negative]

    def _labels(self, atom, world, hypotheses=None, safe=False):
        bit = self.bits[world]
        _atom(atom)
        pending = [atom]
        ancestors = set()
        while pending:
            a = pending.pop()
            if a not in self.ids or a in ancestors:
                continue
            if safe and self.truth.get(_opposite(a), 0) & bit:
                continue
            if hypotheses is None and not (self.truth[a] & bit):
                continue
            ancestors.add(a)
            for body in self.rules[a]:
                pending.extend(body)
        if atom not in ancestors:
            return ()
        groups = sorted({self.ids[a] for a in ancestors})
        labels = defaultdict(set)
        for g in groups:
            nodes = [a for a in self.groups[g] if a in ancestors]
            for a in nodes:
                for k in self.by_atom[a]:
                    if not self.catalog[k][1] & bit:
                        continue
                    if k in self.active:
                        term = frozenset([k]) if hypotheses is None else frozenset()
                    elif hypotheses is not None and k in hypotheses:
                        term = frozenset([k])
                    else:
                        continue
                    _insert(labels[a], term, self.limit)
            while True:
                changed = False
                for a in nodes:
                    for body in self.rules[a]:
                        family = {frozenset()}
                        for b in body:
                            if not labels[b]:
                                family = set()
                                break
                            tmp = set()
                            for x in sorted(family, key=sorted):
                                for y in sorted(labels[b], key=sorted):
                                    _insert(tmp, x | y, self.limit)
                            family = tmp
                        for term in sorted(family, key=sorted):
                            changed |= _insert(labels[a], term, self.limit)
                if not changed:
                    break
        return tuple(sorted(tuple(sorted(v)) for v in labels[atom]))

    def supports(self, atom, world):
        """Enumerate all minimal active sets for a raw signed atom."""
        return self._labels(atom, world)

    def missing(self, atom, world, candidates):
        """Conditional conjunctive requests, NOT assertions or predicted outcomes."""
        if isinstance(candidates, str):
            raise TypeError("expected a collection")
        hypotheses = set(candidates)
        if not hypotheses <= self.catalog.keys():
            raise ValueError("unknown hypothesis")
        options = self._labels(atom, world, hypotheses, safe=True)
        # A newly asserted hypothesis could also trigger an opposing rule.
        # Test each proposed minimal request on a private truth snapshot.
        # A rejected combination is not automatically expanded into supersets.
        viable = []
        for group in options:
            fork = copy(self)
            fork.truth = self.truth.copy()
            fork.update(add=group)
            if fork._labels(atom, world, safe=True):
                viable.append(group)
        return tuple(viable)

    def challenge(self, atom, world):
        """Smallest groups intersecting every proof of this sign.

        These are single points or joint points of dependency worth auditing.
        Never mutate evidence or infer falsity from the lack of a proof.
        """
        paths = self.supports(atom, world)
        if not paths:
            return ()
        frontier = {frozenset()}
        for path in sorted(paths, key=lambda x: (len(x), x)):
            next_frontier = set()
            for cut in sorted(frontier, key=lambda x: (len(x), sorted(x))):
                if cut.intersection(path):
                    _insert(next_frontier, cut, self.limit)
                else:
                    for k in path:
                        _insert(next_frontier, cut | {k}, self.limit)
            frontier = next_frontier
        minimum = min(map(len, frontier))
        return tuple(
            sorted(tuple(sorted(cut)) for cut in frontier if len(cut) == minimum)
        )

    def ask(self, atom, questions):
        """One cheapest sufficient discriminator for known, closed worlds.

        questions maps name to (cost, {world: finite set of possible answers}).
        An answer shared by opposing worlds cannot resolve their disagreement.
        This is an experimental planning hint, never a verdict or state update.
        """
        sign = {}
        for w in self.worlds:
            s = self.status(atom, w)
            if s not in ("supported", "refuted"):
                return None
            target = atom if s == "supported" else _opposite(atom)
            if not self._labels(target, w, safe=True):
                return None
            sign[w] = s
        if len(set(sign.values())) < 2:
            return None
        useful = []
        for name, (cost, answers) in questions.items():
            if (
                not _valid(name)
                or type(cost) is not int
                or cost < 0
                or set(answers) != set(self.worlds)
            ):
                raise ValueError("invalid question")
            buckets = {"supported": set(), "refuted": set()}
            for w, values in answers.items():
                if (
                    not isinstance(values, (set, frozenset))
                    or not values
                    or not all(map(_valid, values))
                ):
                    raise ValueError("need possible answer set for every world")
                buckets[sign[w]].update(values)
            if buckets["supported"].isdisjoint(buckets["refuted"]):
                useful.append((cost, name))
        return min(useful)[1] if useful else None

    def verdict(self, atom):
        """All worlds must have a non-disputed proof. No external side effect."""
        states = {self.status(atom, w) for w in self.worlds}
        if "conflict" in states or {"supported", "refuted"} <= states:
            return "conflict"
        if "unknown" in states:
            return "unknown"
        target = _opposite(atom) if states == {"refuted"} else atom
        try:
            if all(self._labels(target, w, safe=True) for w in self.worlds):
                return next(iter(states))
        except SupportLimit:
            pass
        return "review"
