import json
from tempfile import TemporaryDirectory
from frontiers.inference.engine import Engine, Fact, Rule
from demo import REQUEST, work
from .ledger import start, claim, outcome


def measure():
    rows = {}
    for alternate in (False, True):
        e = Engine([Fact("a", "source"), Fact("b", "source"), Fact("c", "other")],
                   [Rule("read", ("source",)), Rule("use", ("read",))])
        def view():
            return [e.verdict(x) for x in ("read", "use", "other")]
        e.update(add=["a", "c"] + (["b"] if alternate else []))
        initial = view()
        with TemporaryDirectory() as d:
            s = start(d)
            r = dict(REQUEST, epoch=e.epoch)
            a, _ = claim(s, r)
            s.settle("b", a, work(a, r))
            e.update(remove=["a"])
            rows["dual" if alternate else "single"] = dict(
                initial=initial, removed=view(), unchanged=claim(s, r)[1],
                refreshed=outcome(lambda: claim(s, dict(r, epoch=e.epoch))))
    return rows


if __name__ == "__main__":
    print(json.dumps(measure()))
