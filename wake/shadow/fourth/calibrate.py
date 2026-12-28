"""Unscored wiring checks with a separate parameter order and three visibility levels."""
import json
from pathlib import Path
import random
import tempfile

from dynamics import BATCHES, PANELS, observations
from reference import ref_decisions, ref_outputs
from run import frozen, observer, pack, query


def calibration(room):
    rng = random.Random(409)
    n = 0
    probe_count = 0
    with observer(room) as p:
        for code in "".join(BATCHES):
            for r in range(4):
                params = (r, rng.randrange(4), rng.randrange(4), rng.randrange(4))
                observed, record = observations(code, params)
                answers, expected = ref_outputs(code, *params)
                assert pack(record) == pack(expected) and observed == answers, (code, params)
                for step in record["actions"]:
                    assert step["used"] == step["removed"] and 1 <= len(step["used"]) <= 4
                for name, calls in record["probes"].items():
                    assert name in {"base", "reopen"} and calls == [1, 2, 3]
                    probe_count += len(calls)
                reference = ref_decisions(answers)
                for size in (14, 15, 17):
                    reply = query(p, {k: observed[k] for k in PANELS[:size]})
                    wanted = dict(reference)
                    if size < 17:
                        wanted["path"] = None
                    if size == 14:
                        wanted["first"] = None
                    assert reply == wanted
                n += 1
    assert n == 52 and probe_count == 24
    return dict(seed=409, examples=n, predictions=n*17*3, comparisons=n*3,
                opened_probes=probe_count, unauthorized_probes=0, read_set_differences=0,
                independent_mismatches=0, visibility_levels=[14, 15, 17])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    assert frozen() == json.loads(Path(__file__).with_name("freeze.json").read_bytes())
    with tempfile.TemporaryDirectory() as folder:
        print(json.dumps(calibration(Path(folder)), indent=2))
