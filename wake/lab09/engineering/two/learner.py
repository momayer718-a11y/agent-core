"""Compile a rule from visible job receipts. Never supplied the actual wiring."""

from collections import defaultdict
from functools import lru_cache
from itertools import combinations, permutations


def encode(words, s):
    return sum(w << (s*i) for i, w in enumerate(words))


def future_pairs(s, jobs):
    used = {tuple(sorted(p)) for p in jobs}
    return tuple(p for p in combinations(range(s+1), 2) if p not in used)


def chain_masks(s, jobs):
    """Formal sums of old requests with cancellation at shared terminals."""
    vertices = {0: 0}
    for _ in range(s):
        for k, (u, v) in enumerate(jobs):
            if u in vertices:
                vertices[v] = vertices[u] ^ (1 << k)
            elif v in vertices:
                vertices[u] = vertices[v] ^ (1 << k)
    if len(jobs) != s or len(vertices) != s+1:
        raise ValueError("historical requests must span the terminals as a tree")
    return tuple(vertices[a] ^ vertices[b] for a, b in future_pairs(s, jobs))


@lru_cache(maxsize=2)
def possible_codes(s, jobs):
    """Represent each site by its sides of the s cuts, with site zero at zero."""
    future = future_pairs(s, jobs)
    result = []
    for tail in permutations(range(1, 1 << s), s):
        code = (0,)+tail
        # Unit-distance pairs must connect all sites and use each direction once.
        reached = {0}
        used = set()
        for _ in range(s):
            for v in code:
                if v in reached:
                    continue
                for b in range(s):
                    if v ^ (1 << b) in reached:
                        reached.add(v)
                        used.add(b)
                        break
        if len(reached) == s+1 and len(used) == s:
            old = encode((code[i] ^ code[j] for i, j in jobs), s)
            new = tuple(code[i] ^ code[j] for i, j in future)
            result.append((old, new))
    return tuple(result)


def index(s, jobs, missing):
    by_observation = defaultdict(list)
    for old, new in possible_codes(s, jobs):
        by_observation[old & ~missing].append(new)
    return by_observation


def freeze(s, coefficients, missing, visible, candidates):
    """One anonymous book of tokens for unobserved pairs, in pair order."""
    if not candidates or visible & missing:
        raise ValueError("inconsistent history")
    full = (1 << s)-1
    rules = []
    for column, selected in enumerate(coefficients):
        guess = unknown = 0
        for k in range(s):
            if selected >> k & 1:
                guess ^= (visible >> (k*s)) & full
                unknown |= (missing >> (k*s)) & full
        paths = {choice[column] for choice in candidates}
        mandatory, possible = full, 0
        for path in paths:
            mandatory &= path
            possible |= path
        minimal = tuple(sorted(p for p in paths
                               if not any(r != p and r & p == r for r in paths)))
        rules.append((guess, guess & ~unknown, guess | unknown, mandatory, possible, minimal))
    return tuple(rules)
