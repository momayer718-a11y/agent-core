"""Offline reproduction from this directory. Run with python3.14 -B verify.py.

The full check starts real processes and synchronizes many small, temporary
files on local disk. It may take several minutes. No live repository is needed.
"""

import hashlib
import json
import unittest
from pathlib import Path

import errors
import fanout
import faults
import omissions
import reference
import test_blocks
import transfer

ROOT = Path(__file__).resolve().parent


def _snapshot() -> dict:
    return {p.name: (p.stat().st_size, p.stat().st_mtime_ns,
                     hashlib.sha256(p.read_bytes()).digest())
            for p in ROOT.iterdir() if p.is_file()}


def _same(name, value, compact=False):
    settings = {"separators": (",", ":")} if compact else {"indent": 2}
    actual = (json.dumps(value, sort_keys=True, **settings) + "\n").encode()
    if (ROOT / name).read_bytes() != actual:
        raise ValueError("recomputed data differs: " + name)


def _engineering():
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_blocks)
    result = suite.run(unittest.TestResult())
    if not result.wasSuccessful() or result.skipped or result.testsRun != 14:
        detail = "\n".join(message for _, message in result.errors + result.failures)
        raise RuntimeError("block test failure or incomplete run\n" + detail)
    _same("ENGINEERING.json", faults.run())
    print("OK 14 unit tests, process exits, lost replies and late parts", flush=True)


def _trial(n):
    print(f"Rebuilding {n}-port batches on local temporary files", flush=True)
    prepared = transfer.prepare(n)
    packet = prepared[0]
    if n == 6:
        _same("RULES.json", packet, compact=True)
    answers = transfer.send(packet)
    if n == 6:
        _same("FORECASTS.json", answers, compact=True)
    scores = transfer.score(n, prepared, answers)
    loss = omissions.analyze(n)
    noise = errors.run(n)
    extra = fanout.run(n)
    if n == 4:
        _same("DEV.json", scores)
        _same("OMIT_DEV.json", {"development": loss, "witnesses": omissions.witnesses()})
        _same("ERR_DEV.json", noise)
        _same("FAN_DEV.json", extra)
    else:
        _same("HELD.json", scores)
        _same("OMISSIONS.json", loss)
        _same("LOSS.json", noise)
        _same("FANOUT.json", extra)
    reference.verify(n, scores, packet, answers, loss, noise, extra)
    print(f"OK {n} ports, {scores['questions_per_method_and_schedule']} questions per arm, "
          "independent checks passed", flush=True)


def main():
    before = _snapshot()
    _engineering()
    _trial(4)
    _trial(6)
    if before != _snapshot():
        raise RuntimeError("source directory changed")
    print("OK all recorded data reproduced byte for byte")


if __name__ == "__main__":
    main()
