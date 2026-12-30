"""Use each captured calendar once per mechanical setting, then restore multiplicities."""

from itertools import product

from check_intake import verify
from evidence import proof
from neutral import ALL
import study
from tally import report


def plans(samples):
    words = sorted({item["word"] for item in samples})
    cases = [[pair, mode, out, 15, 2, "7777"+word]
             for word, pair, mode, out in product(words, (3, 5, 6), ("bind", "carry"), (6, 2, 3))]
    order = [18*words.index(s["word"])+n for s in samples for n in range(18)]
    return cases, order


def run(samples, progress=None):
    source = verify(samples)
    cases, index = plans(samples)
    raw = study.run(cases, ALL, progress)
    expanded = [raw[i] for i in index]
    return raw, dict(source=source, index=index, measured=report(expanded, ALL)), proof(expanded)
