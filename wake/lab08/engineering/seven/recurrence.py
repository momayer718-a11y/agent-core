"""Price first errors and possible repairs without pooling the two workers."""

from collections import Counter, defaultdict

from archive import Sheet, digits, last_five
from plant import clocks, require
from scope import ADAPT, LOCAL


MEASURES = ("cases at_risk mistakes missed changed hits first_cost_p first_cost_f "
            "remaining censored future_bad repeats fixed later_single quiet_again joint "
            "clean future_p future_f proved recurring same_end_diff").split()


def blocks(values, size):
    return "/".join("".join(f"{n:x}" for n in values[j:j + size])
                    for j in range(0, len(values), size))


def false_at(path, best):
    return [i for i, (a, b) in enumerate(zip(path, best, strict=True))
            if i >= 12 and a[0] < b[0]]


def reappearance(items, size, j, start):
    signature = tuple(a.meters for a in items[j - 4:j + 1])
    return [i for i in range(j + size, len(items), size)
            if tuple(a.meters for a in items[i - 4:i + 1]) == signature
            and start[i][0] == 0]


def later_bill(items, k, path, quiet):
    saved = [0, 0]
    clean = True
    for i in range(k + 1, len(items)):
        here = clocks(items[i], path[i])
        base = clocks(items[i], quiet[i])
        for s in (0, 1):
            saved[s] += base[0][s] - here[0][s]
            clean &= (here[0][s] <= base[0][s] and here[1][s] <= base[1][s]
                      and path[i][3 + s] <= quiet[i][3 + s])
    return clean, saved


class Recurrence:
    def __init__(self):
        self.events = Sheet("id rule first own last depth " + " ".join(MEASURES[1:]))
        self.alias = Sheet("id first same_good count")
        self.sums = defaultdict(Counter)
        self.witnesses = defaultdict(list)
        self.queries = []
        self.prefixes = {}

    def record(self, idx, items, size, lag, dock, paths, minds):
        q, ideal, regular = paths["quiet"], paths["oracle"], paths["keep"]
        original = false_at(q, ideal)
        k = original[0] if original else None
        again = reappearance(items, size, k, q) if original else []
        require(all(ideal[j][0] == 1 for j in again), "not an actual repetition")
        prefix = -1
        for i, a in enumerate(items):
            code = (prefix, a.meters, q[i - 1][0] if i else -1, q[i - 1][2] if i else -1)
            prefix = self.prefixes.setdefault(code, len(self.prefixes))
            if k == i:
                self.queries.append((idx, k, prefix))
                break
            if i >= 12 and q[i][0] == ideal[i][0] == 0:
                self.witnesses[prefix].append(idx)

        for name in LOCAL:
            path, brain = paths[name], minds[name]
            wrong = false_at(path, ideal)
            miss = sum(t[0] > b[0] for t, b in zip(path[12:], ideal[12:]))
            hits = sum(t[0] == b[0] == 0 for t, b in zip(path[12:], ideal[12:]))
            physical = [i for i, t in enumerate(path) if i >= 12 and not t[0] and t[2] > 1]
            require(wrong == physical, "wrong first signal")
            if name in ADAPT:
                stop = k + 1 if original else len(items)
                require(path[:stop] == q[:stop], "unequal prior history")
            a = 12 + size * 4
            proven = brain.states[a] == brain.states[a + size]
            if proven:
                require(path[a:a + size] == path[a + size:], "cycle inconsistency")
                require(ideal[a:a + size] == ideal[a + size:], "changing target")
            recurring = int(proven and any(j >= a + size for j in wrong))
            changed = sum(x != y for x, y in zip(brain.levels[12:], brain.levels[13:]))
            v = Counter(cases=1, mistakes=len(wrong), missed=miss, hits=hits,
                        changed=changed, proved=int(proven), recurring=recurring,
                        same_end_diff=int(last_five(path) == last_five(q)
                                          and len(wrong) != len(original)))
            # Only the five adaptive modes share the first mistake by design.
            if name in ADAPT and original:
                pa = clocks(items[k], path[k])[0]
                pb = clocks(items[k], regular[k])[0]
                v.update(at_risk=1, first_cost_p=pa[0] - pb[0], first_cost_f=pa[1] - pb[1],
                         censored=int(k + 1 == len(items)), remaining=len(items) - k - 1,
                         future_bad=len(wrong) - 1, repeats=len(again))
                single = any(path[j - 1][0] == path[j + 1][0] == 1
                             and path[j][0] == ideal[j][0] == 0
                             for j in range(k + 2, len(items) - 1))
                fixed = any(path[j][0] == 1 for j in again)
                joint = bool(fixed and len(wrong) == 1 and single)
                clean, saved = later_bill(items, k, path, q)
                v.update(fixed=int(fixed), later_single=int(single), quiet_again=int(bool(again)),
                         joint=int(joint), clean=int(clean and joint), future_p=saved[0],
                         future_f=saved[1])
            self.events.append(idx, name, "" if k is None else k, wrong[0] if wrong else "",
                               wrong[-1] if wrong else "", blocks(brain.levels[12:], size),
                               *(v[m] for m in MEASURES[1:]))
            for category, level in (("all", "*"), ("lag", lag), ("dock", dock),
                                    ("target", last_five(ideal))):
                self.sums[name, category, str(level)].update(v)

    def export(self, tag):
        for idx, k, prefix in self.queries:
            peers = self.witnesses[prefix]
            self.alias.append(idx, k, min(peers) if peers else "", len(peers))
        totals = Sheet("rule dimension value " + " ".join(MEASURES))
        for key, values in sorted(self.sums.items()):
            totals.append(*key, *(values[m] for m in MEASURES))
        return {tag + "_repair.csv": self.events.text(),
                tag + "_opponents.csv": self.alias.text(),
                tag + "_totals.csv": totals.text()}
