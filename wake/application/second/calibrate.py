"""Crash before the synthetic effect. Reconcile a made-up answer, then reopen."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from e1_lab import REQUEST, Store, begin, child, expire, hit, raw, require, settle


def crash(root):
    begin(root, REQUEST)
    os._exit(17)


def reconcile(root):
    store = Store(root)
    attempt = expire(store)
    settle(store, raw(attempt, REQUEST, 99), reconcile=True)


def measure():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        child(crash, root, expected=17)
        store = Store(root)
        held = store.get("b")["held"]
        child(reconcile, root)
        value = hit(root, REQUEST)
        job = Store(root).get("b")
        require(sorted(p.name for p in root.iterdir()) == ["agent-core.sqlite"],
                "unexpected artifact")
        result = dict(exit=17, held_before=held, scanned="unknown",
                      cached=value, count=len(REQUEST["text"].split()), effects=0,
                      held_after=job["held"], used=job["used"], pending=len(store.pending("b")))
        require(result == dict(exit=17, held_before=4, scanned="unknown", cached=99,
                               count=3, effects=0, held_after=0, used=2, pending=0),
                result)
        return result


if __name__ == "__main__":
    print(json.dumps(measure(), sort_keys=True))
