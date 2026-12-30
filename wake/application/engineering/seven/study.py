"""Observer's frozen calendars, controls and study blocks."""

from itertools import permutations, product

from learner import exact

FIRST = {"exact": exact}
CONTROLS = ("bare", "keep", "paid", "any")
WAYS = ("plain", "erase", "cross", "sticky")


def word(pattern, ports):
    a, b, c = [1 << n for n in ports]
    missing = dict(H=0, A=a, B=b, C=c, X=a+b, Y=b+c, Z=a+c)
    return "7777"+"".join(str(7-missing[ch]) for ch in pattern)


def calendars(patterns):
    return [word(pattern, perm) for pattern in patterns for perm in permutations(range(3))]


def development():
    for order, wiring, mode in product(calendars(["AHBHXHAHXHBH"]), (3, 5, 6), ("bind", "carry")):
        yield [wiring, mode, 6, 12, 2, order]


def policies(versions):
    for tag in CONTROLS:
        yield tag, None, tag
    for label, action in versions.items():
        for how in WAYS:
            yield label if how == "plain" else label+"_"+how, action, how


def execute(place, case, versions):
    import mill
    return dict(case=case, arms={tag: mill.work(place, case, action, how)
                                 for tag, action, how in policies(versions)})


def run(cases, versions, progress=None):
    import mill
    data = []
    with mill.workplace() as place:
        for spec in cases:
            data.append(execute(place, spec, versions))
            if progress:
                progress(len(data))
    return data
