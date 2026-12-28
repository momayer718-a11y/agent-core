"""三种规则下试一刀的有限样本校准。不读取访客。"""
from itertools import permutations
from collections import Counter

sizes = (2, 4, 7, 11)
hypotheses = ((2, 4, 7, 11), (11, 7, 4, 2), (7, 11, 2, 4))
for d in range(4):
    if len({p[d] for p in hypotheses}) != 3:
        raise ValueError("ambiguous first reading")


def test(n):
    tally = Counter()
    for dies in permutations(range(4), n):
        # n 把同台刀按字母排，未同台的刀排在后面。试第一把。
        candidates = {tuple(p[i] for i in dies) for p in hypotheses}
        for true in permutations(sizes):
            hits = [p for p in candidates if p[0] == true[0]]
            if len(hits) > 1:
                raise ValueError("multiple")
            if n == 1:
                tally["no_other"] += 1
            elif not hits:
                tally["inconsistent"] += 1
            elif hits[0] == true[:n]:
                tally["identified"] += 1
            else:
                tally["wrong"] += 1
    return dict(tally)


if __name__ == "__main__":
    for n, expected in enumerate([(0, 0, 0, 96), (72, 144, 72, 0),
                                    (72, 360, 144, 0), (72, 360, 144, 0)], 1):
        result = test(n)
        keys = ("identified", "wrong", "inconsistent", "no_other")
        if tuple(result.get(k, 0) for k in keys) != expected:
            raise ValueError(str(n))
        print(n, result)
