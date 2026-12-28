"""Offline fixture producer. Each run represents one isolated operation."""
import hashlib
import json
import sys
from pathlib import Path


def sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def produce(folder, flags, generation):
    req = dict(slot="a", stage="count", revision=1, page=0, words=["one", "two"])
    body = dict(attempt="A", input=sha(req), model="count-v1", output=2,
                provider_id="P", raw_digest=sha(2))
    if generation == 1:
        call = dict(request=req, digest=sha(req), state="done", attempt="A",
                    model="count-v1", receipt=dict(body=body, digest=sha(body)),
                    report="yes" if "reportYes" in flags else "no" if "reportNo" in flags else None)
        (folder / "call.json").write_text(json.dumps(call))
    event = dict(attempt="A", input=sha(req), model="count-v1",
                 output=len(req["words"]), provider_id="P")
    if "same" in flags:
        event = {k: body[k] for k in event}
    for key in event:
        if key in flags:
            event[key] = dict(input=sha("other"), model="count-v2", output=3,
                              provider_id="Q", attempt="B")[key]
    event["revoked"] = "revoked" in flags or (generation == 2 and "thenRevoked" in flags)
    rows = [event]
    if flags & {"double", "omitSecond"} or (generation == 2 and "thenDouble" in flags):
        rows.append(dict(event, provider_id="Q"))
    if "omitSecond" in flags:
        rows = rows[:1]
    if flags & {"empty", "lag"}:
        rows = []
    view = dict(generation=generation, source="caller" if "same" in flags else "service",
                allowed=not ("denied" in flags or generation == 2 and "thenDenied" in flags),
                complete="lag" not in flags, effects=rows,
                at=95 if "age5" in flags else 94 if "age6" in flags else 101 if "future" in flags else 100)
    tmp = folder / "next"
    tmp.write_text("{" if "unreadable" in flags else json.dumps(view))
    tmp.replace(folder / "view.json")


if __name__ == "__main__":
    produce(Path(sys.argv[1]), set(sys.argv[3:]), int(sys.argv[2]))
