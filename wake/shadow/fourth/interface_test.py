"""Exercise the standalone observer using public anonymous panels and damaged copies."""
import json
from pathlib import Path
import tempfile
import sys

from run import HERE, observer, pack
from dynamics import PANELS
from reference import ref_decisions


def examples(rows):
    data = {r["mechanism"]: r["answers"] for r in rows if r["params"] == [1, 2, 0, 3]}
    for code, n in (("R", 14), ("F", 15), ("F", 17), ("R", 17), ("X", 17), ("J", 17)):
        yield {k: data[code][k] for k in PANELS[:n]}


def exercise(rows, room):
    inputs = list(examples(rows))
    clean = pack(inputs[3])
    broken = {
        "missing-panel": pack({k: v for k, v in inputs[3].items() if k != "off"}),
        "unexpected-mechanism": pack(inputs[3] | {"mechanism": "R"}),
        "unexpected-truth": pack(inputs[3] | {"truth": 1}),
        "unexpected-masks": pack(inputs[3] | {"holes": [[1]]}),
        "wrong-length": pack(inputs[3] | {"base": [0, 1]}),
        "out-of-range": pack(inputs[3] | {"base": [0, 1, 4]}),
        "invalid-type": pack(inputs[3] | {"base": [False, 1, 2]}),
        "partial-intervention": pack(inputs[0] | {"splice3": [1, 2, 3]}),
        "duplicate-key": '{"base":[1,2,3],' + clean[1:],
        "truncated": clean[:-1],
    }
    with observer(room) as p:
        def read(line):
            print(line, file=p.stdin, flush=True)
            return json.loads(p.stdout.readline())
        outputs = [read(pack(x)) for x in inputs]
        assert outputs[0]["first"] is None and outputs[0]["path"] is None
        assert outputs[1]["first"] is True and outputs[1]["path"] is None
        assert not outputs[2]["path"] and outputs[3]["path"]
        assert all(row["mask_sensitive"] for row in outputs[4:])
        for i in (2, 3, 4, 5):
            assert outputs[i] == ref_decisions(inputs[i])
        for name, damaged in broken.items():
            assert read(damaged) == {"error": "invalid-panel"}, name
            assert read(clean) == outputs[3], name
    data = lambda batch: "".join(pack(x)+"\n" for x in batch)
    return data(inputs), data(outputs), dict(examples=len(inputs), rejected=list(broken), clean_repeats=len(broken))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    rows = [json.loads(line) for i in range(1, 5)
            for line in (HERE / f"batch{i}.jsonl").read_bytes().splitlines()]
    with tempfile.TemporaryDirectory() as path:
        i, o, counts = exercise(rows, Path(path))
    for name, text in (("examples.jsonl", i), ("expected.jsonl", o)):
        (Path(sys.argv[1]) / name).write_text(text)
    print(json.dumps(counts, indent=2))
