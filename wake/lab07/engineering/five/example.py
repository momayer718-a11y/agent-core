"""Expand held evidence into jobs and paired timing rows. Read only."""

import argparse
import json
from pathlib import Path

from field import Scene, check, decode, name, receipts
from slots import occupancy


def example(version, world, scene):
    check(version in ("pool", "gap") and world in ("press", "meter"), "unknown record")
    path = Path("held_" + version + "_" + world + ".jsonl")
    matching = [r for r in map(json.loads, path.read_text().splitlines()) if r["scene"] == list(scene)]
    check(len(matching) == 1, "not a unique held case")
    record = matching[0]
    cols = {}
    jobs = {}
    comparison = {}
    for key, actions in (("base", [0, 0]), ("trial", record["actions"])):
        rows = decode(scene, world, actions)
        times = {}
        for s, side in enumerate(rows):
            for i, (arrival, submit, start, end) in enumerate(side):
                job = name(s, i)
                spec = ["AB"[s], arrival, 2, 5]
                check(jobs.setdefault(job, spec) == spec, "changed listing")
                times[job] = [submit, start, end]
        cols[key] = times
        comparison[key] = occupancy(times, 2)
    return dict(scene=list(scene), version=version, world=world, capacity=2, jobs=jobs,
                times=cols, occupancy=comparison, first=record["first"],
                joint=record["joint"], hurt=record["hurt"])


def witnesses():
    sample = json.loads(Path("last.json").read_text())["matches"]["within"]["example"]
    out = {}
    for label in ("wait", "now"):
        scene, side, masks, item = sample[label]
        q = item[6]
        obj = example("gap", "press", Scene(*scene))
        rows = decode(Scene(*scene), "press", masks)
        obj["decision"] = dict(job=name(side, q), now=rows[side][q][0],
                               history=receipts(rows, side, q), saved_by_waiting=item[-1])
        out[label] = obj
    check(out["wait"]["decision"]["history"] == out["now"]["decision"]["history"], "pair")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", choices=["pool", "gap"], default="gap")
    parser.add_argument("--world", choices=["press", "meter"], default="press")
    parser.add_argument("--words", type=int, nargs=2, choices=range(16), default=(0, 1))
    parser.add_argument("--cost", type=int, choices=[3, 5], default=3)
    parser.add_argument("--pulse", type=int, nargs=2, metavar=("SIDE", "INDEX"), default=(-1, -1))
    args = parser.parse_args()
    if tuple(args.pulse) not in ((-1, -1), (0, 4), (0, 7), (1, 4), (1, 7)):
        parser.error("use a registered pulse")
    scene = Scene(24, *args.words, args.cost, *args.pulse)
    print(json.dumps(example(args.version, args.world, scene), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
