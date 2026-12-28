"""Shared synthetic writer utilities. No network or external provider."""
import hashlib
import multiprocessing
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "agent_core.py").is_file())
ENGINE = "0b61deebc7565a3c621db78be8ab0416e1fe91ed4bde8f4a25eb0634b9709763"
if hashlib.sha256((ROOT / "agent_core.py").read_bytes()).hexdigest() != ENGINE:
    raise RuntimeError("engine differs from the registered baseline")
sys.path.insert(0, str(ROOT))
from agent_core import Store, sha

SPEC = {"budget": 10, "timeout": 60, "concurrency": 2, "roles": {"count": "reader"}}
REQUEST = {"slot": "doc-1", "stage": "count", "revision": 1, "page": 0,
           "text": "One small example"}


def require(test, label):
    if not test:
        raise RuntimeError(label)


def child(target, *args, expected=0):
    proc = multiprocessing.get_context("spawn").Process(target=target, args=args)
    proc.start()
    proc.join(30)
    if proc.is_alive():
        proc.kill()
        proc.join()
        raise RuntimeError("child timed out")
    require(proc.exitcode == expected, (target.__name__, proc.exitcode))


def begin(root, request):
    store = Store(root)
    store.create("b", SPEC)
    store.change("b", "start")
    attempt, cached = store.claim("b", SPEC, request, "fixture", 4)
    require(attempt and cached is None, "initial claim")
    return store, attempt


def expire(store):
    pending, = store.pending("b")
    with patch("agent_core.time.time", return_value=pending["deadline"]):
        require(store.sweep("b") == 1, "deadline")
    row, = store.pending("b")
    require(row["state"] == "unknown", "expected unknown")
    return row["attempt"]


def raw(attempt, request, output):
    return dict(attempt=attempt, input=sha(request), model="fixture",
                cost=2, input_tokens=0, output_tokens=0, output=output)


def settle(store, receipt, reconcile=False):
    body = dict(receipt, provider_id="stub", raw_digest=sha(receipt))
    require(store.settle("b", body["attempt"], body, reconcile=reconcile), "settle")
    if reconcile:
        store.change("b", "resume")


def hit(root, request):
    attempt, value = Store(root).claim("b", SPEC, request, "fixture", 4)
    require(attempt is None, "expected cached answer")
    return value
