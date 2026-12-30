"""Exhaustive oracle over triples of jobs. Read-only, no fixtures required."""

from itertools import product
import json

from itemdiff import changes


def check():
    identifiers = ("z", "b", "a")
    cases = [(s, a, n, n+x, n+y) for s, a, n, x, y in
             product("BA", range(2), (1, 2), range(3), range(3))]
    total = offset = net_zero = earlier = 0
    for example in product(cases, repeat=3):
        group = {}
        jobs, base, trial = {}, {}, {}
        for j, (s, a, n, b, t) in zip(identifiers, example):
            jobs[j] = [s, a, n, 0]
            base[j] = b
            trial[j] = t
            group.setdefault(s, []).append(j)
        answers = [changes(jobs, base, trial), changes(jobs, trial, base)]
        for left, right, out in ((base, trial, answers[0]), (trial, base, answers[1])):
            if set(out) != {"delta", "sides"} or list(out["delta"]) != ["a", "b", "z"]:
                raise ValueError("job ordering")
            if list(out["sides"]) != sorted(group):
                raise ValueError("group ordering")
            if any(out["delta"][j] + left[j] != right[j] for j in jobs):
                raise ValueError("job conservation")
            for s, subset in group.items():
                up = sorted(j for j in subset if right[j] > left[j])
                down = sorted(j for j in subset if right[j] < left[j])
                first = min(((jobs[j][1], j) for j in up), default=(0, None))[1]
                extra = sum(right[j] for j in up) - sum(left[j] for j in up)
                gain = sum(left[j] for j in down) - sum(right[j] for j in down)
                want = dict(first=first, saved=gain, lost=extra, faster=down, slower=up)
                if out["sides"][s] != want:
                    raise ValueError((example, want, out))
                if out is answers[0]:
                    offset += bool(extra and gain)
                    net_zero += (extra == gain and gain > 0)
                    earlier += bool(up and first != up[0])
        total += 1
    if total != 72**3:
        raise ValueError("denominator")
    return dict(triples=total, arm_orders=total*2, mixed_side_rows=offset,
                net_zero_mixed_rows=net_zero, first_not_lexical_rows=earlier)


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True, indent=2))
