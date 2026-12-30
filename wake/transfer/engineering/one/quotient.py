"""Export already computed future classes. This is a model-derived research table."""

from pathlib import Path

from service import LAYOUTS, Futures, Plant, csv, digits

FILES = ("ports", "classes")


def records():
    p = Plant()
    truth = Futures(p)
    reachable = sorted(i for c in LAYOUTS for i in p.reachable(c))
    names = {}
    for i in reachable:
        names.setdefault(truth.kind[i], "S%04d" % len(names))
    ports = [("layout", "occupancy", "state")]
    rules = {}
    for i in reachable:
        c, x = p.states[i]
        source = names[truth.kind[i]]
        ports.append((digits(c), digits(x), source))
        rule = tuple(v for y, j in zip(p.report[i], p.advance[i]) for v in (y, names[truth.kind[j]]))
        if rule != rules.setdefault(source, rule):
            raise ArithmeticError("a class has two different transition rules")
        for y, j in zip(p.report[i], p.advance[i]):
            if p.report[i][y] != y or p.advance[i][y] != j:
                raise ArithmeticError("blocked requests changed internal movement")
    table = [("state", "out0", "to0", "out1", "to1", "out2", "to2", "out3", "to3")]
    table.extend((name, *row) for name, row in sorted(rules.items()))
    return csv(ports), csv(table)


if __name__ == "__main__":
    for name, data in zip(FILES, records(), strict=True):
        print(name, data.count("\n") - 1, len(data))
        Path(name + ".csv").write_text(data, encoding="utf-8")
