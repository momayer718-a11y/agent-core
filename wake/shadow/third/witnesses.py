"""Compare complete transcripts for histories with different effects."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile

from runner import METHODS, client, execute
from scoring import truth
from world import DEV, commit, digest, encode, frame, gate, schedule

PAIRS = (
    (1, 5, ("single", "twin", "label", "same", "tagged", "removed")),
    (5, 7, ("cross", "reread")),
    (27, 28, METHODS),
    (29, 30, METHODS),
)


def available(case):
    streams = commit(case)
    return {"query": case["query"], "model": case["model"],
            "at0": [gate(case, 0), {k: frame(case, streams, k, 0) for k in "ABTI"}],
            "at1": [gate(case, 1), {k: frame(case, streams, k, 1) for k in "IJ"}]}


def witnesses(logs, room):
    cases = {r["id"]: r["scene"] for r in schedule("dev", DEV)}
    pairs, boundary = [], []
    with client(room) as p:
        for seed in range(1, 4):
            for i, j, methods in PAIRS:
                left, right = [f"D{seed}.{n:02d}" for n in (i, j)]
                facts = [truth(cases[k])[0] for k in (left, right)]
                assert facts[0] != facts[1]
                for method in methods:
                    assert encode(logs[left][method]) == encode(logs[right][method])
                record = dict(ids=[left, right], facts=facts, same_transcripts=list(methods))
                if i in (1, 5):
                    lookups = [logs[k]["lookup"] for k in (left, right)]
                    assert [t["result"]["reason"] for t in lookups] == facts
                    record["lookup_reasons"] = facts
                    if i == 5:
                        assert lookups[0]["turns"][0] == lookups[1]["turns"][0]
                        assert logs[left]["reread"]["result"]["possible"] == ["once", "repeat"]
                else:
                    views = [encode(available(cases[k])) for k in (left, right)]
                    assert views[0] == views[1]
                    record["all_channels_sha256"] = digest(views[0])
                    for method in ("cross", "reread", "lookup", "full"):
                        result = logs[left][method]["result"]
                        assert result["decision"] == "unknown" and result["worlds"] == 81
                    if seed == 1:
                        forced = []
                        for k in (left, right):
                            case = deepcopy(cases[k])
                            case["model"] = "bounded"
                            log = execute(p, case, "full")
                            assert log["turns"] == logs[k]["full"]["turns"]
                            forced.append(log)
                            boundary.append(dict(id=k, actual=truth(case)[0],
                                                 as_declared=logs[k]["full"]["result"],
                                                 forced=log["result"], supported=False))
                        assert encode(forced[0]) == encode(forced[1])
                if seed == 1:
                    record["initial"] = cases[left]["initial"]
                    record["actions"] = [cases[k]["actions"] for k in (left, right)]
                    if i >= 27:
                        record["shared_evidence"] = available(cases[left])
                    else:
                        record["matched_view"] = logs[left][methods[-1]]
                        record["distinct_lookups"] = [logs[k]["lookup"] for k in (left, right)]
                pairs.append(record)
    assert len(pairs) == 12 and len(boundary) == 4
    return dict(pairs=pairs, assumption_probes=boundary)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    with tempfile.TemporaryDirectory() as room:
        print(json.dumps(witnesses(json.loads(Path(sys.argv[1]).read_bytes()), Path(room)), indent=2))
