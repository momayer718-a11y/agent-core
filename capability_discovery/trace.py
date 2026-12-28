"""Replay only synthetic requests and reply hashes, never the original agents."""

import json
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_core import sha
from inheritance.relay import quotes

from . import desk, handoff, passes
from .gateway import Gateway
from .lab.entry import HELP

TRIALS = Path(__file__).with_name("trials.json")


@contextmanager
def rooms():
    with TemporaryDirectory() as full, TemporaryDirectory() as limited:
        store = handoff.prepare(full)
        lib = quotes.catalog(store)[0]
        other = handoff.prepare(limited, True)
        yield {
            "sand": Gateway(lib, "empty"),
            "river": Gateway(lib, "native"),
            "larch": Gateway(lib, "opaque"),
            "fern": desk.Desk(store),
            "atlas": desk.Desk(store, old_only=True),
            "fog": desk.Desk(other),
        }


def replay(room, item):
    if item["op"] == "--help":
        value = HELP
    elif item["op"] == "list":
        value = room.visible()
    elif item["op"] == "show":
        value = room.show(item["id"])
    elif item["op"] == "run":
        value = room.call(item["id"], item["payload"])
    else:
        raise ValueError("unknown operator action")
    if sha(value) != item["reply_hash"]:
        raise ValueError("reply changed")
    return value


def study():
    summary = defaultdict(Counter)
    calls = defaultdict(Counter)
    witnesses = defaultdict(dict)
    same = passes.envelope(desk.development())
    changed = passes.envelope(passes.fixture())
    records = json.loads(TRIALS.read_text(encoding="utf-8"))
    with rooms() as sites:
        for item in records:
            name = item["room"]
            result = replay(sites[name], item)
            summary[name][item["op"]] += 1
            if item["op"] == "run":
                code = item["id"]
                calls[name][code] += 1
                if name == "fern" and item["payload"] in (same, changed):
                    condition = "same" if item["payload"] == same else "changed"
                    witnesses[condition][code] = {
                        "first": result["tree"].get("ask"),
                        "worst": result["worst"],
                        "digest": sha(result),
                    }
        expected = {
            handoff.route(sites["fern"], kind) for kind in (desk.LEGACY, desk.NEW)
        }
        if (
            set(summary) != set(sites)
            or set(witnesses) != {"same", "changed"}
            or any(set(pair) != expected for pair in witnesses.values())
        ):
            raise ValueError("paired evidence missing")
    return {
        "records": len(records),
        "operations": summary,
        "calls": calls,
        "observed_pair": witnesses,
    }


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, sort_keys=True))
