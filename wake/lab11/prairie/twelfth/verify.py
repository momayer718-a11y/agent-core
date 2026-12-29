"""Read-only reproduction with a scoring barrier and an independent calculation."""
import contextlib
import csv
import io
import json
from pathlib import Path
import re
import sys

if not __debug__:
    raise RuntimeError("Assertions must be enabled")
sys.dont_write_bytecode = True

import baseline
import challenges
import faces
import figure
import independent
from panel import MODES, Panel, ZERO, layouts, split, waves

HERE = Path(__file__).resolve().parent


def capture(packets):
    """Receive opaque arrival streams only. No origin or intervention data."""
    rest = split(ZERO,ZERO+ZERO)
    recordings = []
    for exposure in range(16):
        sheet = Panel(exposed=exposure)
        memo = {}
        blocked = {}
        traces = []
        for stream in packets:
            state = sheet.initial
            record = []
            for t,events in enumerate(stream):
                if (state,events) not in memo:
                    target = sheet.tick(state,events)
                    memo[state,events] = target,sheet.open_lines(target)
                state,paths = memo[state,events]
                if t >= 13:
                    record.append(paths)
            new = sheet.tick(state,rest)
            if new not in blocked:
                blocked[new] = sheet.trace_back(new,rest)
            record.append(blocked[new])
            assert new == state
            traces.append(tuple(record))
        recordings.append(tuple(traces))
    return tuple(recordings)


def after_only():
    designs = list(layouts())
    # Store only the results for the selected shape in the four control modes.
    tests = [tuple(waves(a,b)[0]) for a,b in designs]
    frozen = capture(tests)
    selected = {"both":frozen[7]}
    sheet = Panel(exposed=7)
    rest = split(ZERO,ZERO+ZERO)
    for mode in MODES[1:]:
        result = []
        for a,b in designs:
            packets = waves(a,b,mode)[0]
            path = list(baseline.path(sheet,packets+[rest]))
            result.append(tuple(sheet.open_lines(v) for v in path[13:]))
        selected[mode] = tuple(result)
    print("captured all 16 shapes and controls before scoring",flush=True)
    with (HERE/"wiring.tsv").open() as f:
        expected = {(r["mode"],r["main"],r["peer"]):r for r in csv.DictReader(f,delimiter="\t")}
    counts = [0]*16
    for ix,(a,b) in enumerate(designs):
        for mode in MODES:
            live = tests[ix] if mode=="both" else waves(a,b,mode)[0]
            shifted = []
            for i in range(4):
                cut = waves(a,b,mode,avoid=i)[0]
                changed = [j for j in range(8) if any(s.y[j]!=t.y[j]
                           for s,t in zip(live,cut,strict=True))]
                shifted.append(sum(2**j for j in changed))
            if mode=="both":
                truth = tuple(shifted)
                for g in range(16):
                    counts[g] += int(frozen[g][ix][-1] == truth)
            ident = (mode,"".join(map(str,a)),"".join(map(str,b)))
            row = expected.pop(ident)
            def decode(text):
                return tuple(int(v,16) for v in text.split("."))
            assert truth == decode(row["truth"])
            assert tuple(shifted) == decode(row["observed"])
            assert selected[mode][ix] == tuple(decode(row[k]) for k in
                ["pre",*map(str,range(1,9)),"next"])
    assert not expected
    with (HERE/"faces.jsonl").open() as f:
        assert counts == [json.loads(next(f))["n"]["next_exact"] for _ in range(16)]
    assert counts[7] == 216 and sum(counts)==216
    print("post-hoc branch interventions matched",flush=True)


def regenerate(func,name):
    result = io.StringIO()
    with contextlib.redirect_stdout(result):
        func()
    data = result.getvalue().encode("utf-8")
    assert data == (HERE/name).read_bytes(), name
    print("matched",name,len(data),"bytes",flush=True)


def main():
    for p in HERE.glob("*.md"):
        for link in re.findall(r"\]\(([^()]+)\)",p.read_text()):
            assert Path(link).name == link and (HERE/link).is_file(),link
    after_only()
    for func,filename in [(baseline.main,"baseline.jsonl"),(faces.main,"faces.jsonl"),
                          (faces.detail,"wiring.tsv"),(challenges.main,"challenges.jsonl"),
                          (independent.main,"independent.txt"),(figure.main,"readout.svg")]:
        regenerate(func,filename)
    print("OK")


if __name__ == "__main__":
    main()
