from film import generate, write
from tally import stats, read
from collections import Counter


def new():
    return generate(71000, 4096, 6, 5, 14, 15, True)


def extra(records):
    for k in [2, 3, 4, 5]:
        count = Counter()
        sheets = Counter()
        examples = {}
        for rec in records:
            cases = set()
            for (p, _), (d, i, u), (e, j, v) in zip(rec[1], rec[k][1], rec[k ^ 1][1], strict=True):
                if not e or e >= (d or 999):
                    continue
                for name, ok in [('on_at_loss', (rec[k][0] or 999) > e),
                                 ('still_idle', not i or i > e),
                                 ('later_current', i > e),
                                 ('then_needed', i > e and u),
                                 ('both_then_needed', i > e and u and not j)]:
                    if ok:
                        count[name] += 1
                        cases.add(name)
                        examples.setdefault(name, (rec[0], p))
            sheets.update(cases)
        yield [dict(sorted(count.items())), dict(sorted(sheets.items())), dict(sorted(examples.items()))]


if __name__ == '__main__':
    write(new())
