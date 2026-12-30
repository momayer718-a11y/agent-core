"""Paired executions with the original labels and with bijectively relabelled meters."""

import json

from grade import grade, twins
from relations import learn
from rig import CHANNELS, MODES, QUERIES, Rig, csv_text
from trial import ROOT, records


METHODS = ("single", "diff", "signed", "support", "reply")
START = (2, 0, 1, 3)


def recode(snapshot):
    flip = {"0": "1", "1": "0", "2": "2", "3": "3"}
    return "".join(flip[v] if key in "GHM" else v
                   for key, v in zip(CHANNELS, snapshot, strict=True))


def unchanged(snapshot):
    return snapshot


CODES = {"plain": unchanged, "coded": recode}


class Display(Rig):
    def __init__(self, world, spec, transform):
        _, site, cut, mode = spec
        super().__init__(world, START, QUERIES.index(site), cut, mode)
        self.transform = transform

    def snapshot(self):
        return self.transform(super().snapshot())


def develop():
    old = (ROOT / "catalog.csv").read_text(encoding="utf-8")
    return {tag: learn(old, CHANNELS, change) for tag, change in CODES.items()}


def fold(world, rows, dictionary):
    """Store shared readings once. Validate every field against its expansion."""
    groups = {}
    for tag in CODES:
        for trace in rows[world + "_" + tag]:
            key = (trace.order, trace.site, trace.cut)
            bundle = groups.setdefault(key, {})
            if (tag, trace.mode) in bundle:
                raise ArithmeticError("duplicate trace")
            bundle[tag, trace.mode] = trace
    if len(groups) != 6561:
        raise ArithmeticError("schedule count")
    labels = [code + "_" + mode for code in CODES for mode in MODES]
    output = [["order", "site", "cut", "normal", "shifted", "old", "faulty", *labels]]
    for (word, site, cut), bundle in sorted(groups.items()):
        normal = bundle["plain", "quiet"]
        bad = bundle["plain", "physical"]
        t = word.find(site, cut)
        head = [word, site, cut, "/".join(normal.closed), "/".join(bad.closed),
                normal.proposed, bad.outcomes]
        for code, change in CODES.items():
            for mode in MODES:
                log = bundle[code, mode]
                if mode == "arrival" and t >= 0:
                    close = normal.closed[:t + 1] + bad.closed[t + 1:]
                    door = normal.closed[:t] + bad.closed[t:-1]
                elif mode in ("physical", "meter"):
                    close, door = bad.closed, bad.closed[:-1]
                else:
                    close, door = normal.closed, normal.closed[:-1]
                actual = normal.proposed if mode in ("quiet", "meter") else bad.outcomes
                if not (log.closed == tuple(map(change, close))
                        and log.openings == tuple(map(change, door))
                        and log.proposed == normal.proposed and log.outcomes == actual):
                    raise ArithmeticError("cannot factor a record without loss")
                head.append(dictionary.setdefault(log.masks, len(dictionary)))
        output.append(head)
    return csv_text(output)


def rebuild():
    frozen = json.loads((ROOT / "extended.json").read_text(encoding="utf-8"))
    batches = {}
    seals = []
    files = {}
    dictionary = {}
    for world in sorted(frozen["plain"]):
        for code, change in CODES.items():
            def factory(kind, spec):
                return Display(kind, spec, change)

            cases, marks = records({world: frozen[code][world]}, "relations.py", METHODS, 7,
                                   (3,), MODES, factory)
            group = world + "_" + code
            batches[group] = cases[world]
            for line in marks.splitlines()[1:]:
                seals.append(group + "," + line.split(",", 1)[1])
        files["seven_" + world + ".csv"] = fold(world, batches, dictionary)
    files["patterns.csv"] = csv_text([["number", *METHODS]] +
                                     [[number, *masks] for masks, number in dictionary.items()])
    files["seven_marks.csv"] = "world,mode,index,phase,batch,check\n" + "\n".join(seals) + "\n"
    files["seven_scores.csv"] = grade(batches, METHODS)
    files["seven_pairs.csv"] = twins(batches)
    return files


if __name__ == "__main__":
    print(rebuild()["seven_scores.csv"], end="")
