"""A separate local effect file and a disposable ledger."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from agent_core import Store, sha
from demo import REQUEST, work
from .ledger import start, claim, child, outcome


def interrupted(root, write):
    a, _ = claim(Store(root), model="fixture")
    if write:
        with (Path(root) / "effect").open("x") as f:
            json.dump(dict(work(a, REQUEST), model="fixture"), f)
            f.flush()
            os.fsync(f.fileno())
    os._exit(17)


def probe(mode):
    with TemporaryDirectory() as d:
        start(d)
        child(interrupted, d, mode == "after", code=17)
        s = Store(d)
        row, = s.pending("b")
        a = row["attempt"]
        fn = lambda: claim(s, model="fixture")
        before = outcome(fn)
        with patch("agent_core.time.time", return_value=row["deadline"]):
            swept = s.sweep("b")
        path = Path(d) / "effect"
        result = dict(effect=int(path.exists()), before=before, swept=swept,
                      state=s.pending("b")[0]["state"], held=s.get("b")["held"],
                      retry=outcome(fn), resume=outcome(lambda: s.change("b", "resume")))
        if mode != "before":
            raw = (json.loads(path.read_text()) if path.exists() else
                   dict(work(a, REQUEST), model="fixture", output=99))
            if path.exists() and raw != dict(work(a, REQUEST), model="fixture"):
                raise RuntimeError("wrong effect")
            body = dict(raw, provider_id="stub", raw_digest=sha(raw))
            settle = lambda b: s.settle("b", a, b, reconcile=True)
            result.update(ordinary=outcome(lambda: s.settle("b", a, body)),
                          missing=outcome(lambda: settle(raw)),
                          accepted=settle(body), duplicate=settle(body),
                          conflict=outcome(lambda: settle(dict(body, output=0))))
            s.change("b", "resume")
            result.update(cache=fn()[1], used=s.get("b")["used"])
        result.update(open=len(s.pending("b")), remaining=s.get("b")["held"])
        return result


def measure():
    return {k: probe(k) for k in ("before", "after", "invented")}


if __name__ == "__main__":
    print(json.dumps(measure()))
