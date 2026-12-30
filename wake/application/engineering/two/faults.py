"""Replay real process loss and two unsafe controls in disposable directories."""

import json
import os
import stat
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import blocks

CHECK = TestCase()
DATA = bytes(range(256)) * 1024 + b"!"
POINTS = ("created", "partial", "file_synced", "linked", "cleaned", "dir_synced", "returned")
PARTS = {"A1": b"one", "A2": DATA, "A3": b"three", "B1": b"independent"}


def _interrupt(point: str, target: Path) -> None:
    """Exit immediately after the real syscall. No exception or stack unwinding."""
    def observe(name, operation):
        def call(*args, **kwargs):
            result = operation(*args, **kwargs)
            if name == "open":
                label = "created" if args[1] & os.O_EXCL else None
            elif name == "fsync":
                label = "dir_synced" if stat.S_ISDIR(os.fstat(args[0]).st_mode) else "file_synced"
            else:
                label = {"write": "partial", "link": "linked", "unlink": "cleaned"}[name]
            if label == point:
                os._exit(81)
            return result
        return call

    for name in ("open", "write", "fsync", "link", "unlink"):
        setattr(os, name, observe(name, getattr(os, name)))
    if blocks.install(target, DATA) and point == "returned":
        os._exit(81)
    raise RuntimeError("cut was not reached")


def _child(action: str, target: Path) -> None:
    if action in POINTS:
        _interrupt(action, target)
    if action == "unsafe":
        with target.open("xb", buffering=0) as stream:
            stream.write(DATA[:7])
            os._exit(82)
    if action == "inspect":
        missing, wrong = [], []
        for key, value in PARTS.items():
            try:
                actual = (target / key).read_bytes()
            except FileNotFoundError:
                missing.append(key)
                continue
            if actual != value:
                wrong.append(key)
        print(json.dumps({"missing": missing, "wrong": wrong}))
        return
    if action == "retry":
        payload = DATA
    elif action == "wrong":
        payload = DATA[:-1] + b"?"
    else:
        payload = PARTS[action]
    try:
        outcome = "new" if blocks.install(target, payload) else "same"
    except ValueError:
        outcome = "conflict"
    print(json.dumps(outcome))


def _call(action: str, target: Path, exit_code: int = 0):
    result = subprocess.run([sys.executable, "-B", Path(__file__).resolve(),
                             action, target], capture_output=True, text=True, timeout=30)
    CHECK.assertEqual(result.returncode, exit_code, result.stderr)
    CHECK.assertFalse(result.stderr)
    if exit_code:
        CHECK.assertEqual(result.stdout, "")
        return None
    return json.loads(result.stdout)


def _image(path: Path) -> tuple:
    metadata = path.lstat()
    CHECK.assertTrue(stat.S_ISREG(metadata.st_mode))
    return metadata.st_dev, metadata.st_ino, metadata.st_mtime_ns, path.read_bytes()


def _cuts(root: Path) -> list[dict]:
    reports = []
    for i, point in enumerate(POINTS):
        folder = root / point
        folder.mkdir()
        target = folder / "part"
        _call(point, target, 81)
        visible = target.exists()
        CHECK.assertEqual(visible, i >= POINTS.index("linked"))
        others = list(set(folder.iterdir()) - {target})
        CHECK.assertEqual(len(others), int(i <= POINTS.index("linked")))
        residue = "none"
        if others:
            orphan = others[0]
            raw = orphan.read_bytes()
            CHECK.assertTrue(orphan.name.startswith(".pending-"))
            if point == "created":
                CHECK.assertFalse(raw)
                residue = "empty"
            elif point == "partial":
                CHECK.assertTrue(0 < len(raw) < len(DATA) and DATA.startswith(raw))
                residue = "prefix"
            elif point == "linked":
                CHECK.assertTrue(orphan.samefile(target))
                residue = "hard_link"
            else:
                CHECK.assertEqual(raw, DATA)
                residue = "complete"
        if visible:
            CHECK.assertEqual(target.read_bytes(), DATA)
        before = {p: _image(p) for p in folder.iterdir()}
        response = _call("retry", target)
        CHECK.assertEqual(response, "same" if visible else "new")
        CHECK.assertEqual(target.read_bytes(), DATA)
        CHECK.assertEqual(set(folder.iterdir()), set(before) | {target})
        CHECK.assertEqual(before, {p: _image(p) for p in before})
        saved = _image(target)
        CHECK.assertEqual(_call("wrong", target), "conflict")
        CHECK.assertEqual(saved, _image(target))
        reports.append({"after": point, "visible": visible, "residue": residue, "retry": response})
    return reports


def _controls(root: Path) -> dict:
    partial = root / "direct"
    _call("unsafe", partial, 82)
    CHECK.assertEqual(partial.read_bytes(), DATA[:7])
    outcome = _call("retry", partial)
    CHECK.assertEqual(outcome, "conflict")
    CHECK.assertEqual(partial.read_bytes(), DATA[:7])

    # First writer checked an empty target. A concurrent winner finishes
    # before the first writer executes a blind replacement.
    final = root / "blind"
    CHECK.assertFalse(final.exists())
    staged = root / "pending"
    staged.write_bytes(b"late")
    CHECK.assertEqual(_call("retry", final), "new")
    CHECK.assertEqual(final.read_bytes(), DATA)
    os.replace(staged, final)
    CHECK.assertEqual(final.read_bytes(), b"late")
    return {"direct_bytes_visible": 7, "direct_retry": outcome, "blind_overwrote_winner": True}


def _late(root: Path) -> dict:
    folder = root / "packet"
    folder.mkdir()
    outcomes = []
    for key in ("B1", "A3", "A1", "A3"):
        outcomes.append(_call(key, folder / key))
    _call("partial", folder / "A2", 81)
    initial = _call("inspect", folder)
    CHECK.assertEqual(initial, {"missing": ["A2"], "wrong": []})
    before = {p: _image(p) for p in folder.iterdir()}
    outcomes.append(_call("A2", folder / "A2"))
    for key in PARTS:
        outcomes.append(_call(key, folder / key))
    CHECK.assertEqual(before, {p: _image(p) for p in before})
    CHECK.assertEqual(outcomes, ["new", "new", "new", "same", "new"] + ["same"] * 4)
    after = _call("inspect", folder)
    CHECK.assertEqual(after, {"missing": [], "wrong": []})
    # A full set of names cannot establish that every file has the right bytes.
    bad = root / "misplaced"
    bad.mkdir()
    for key, value in PARTS.items():
        (bad / key).write_bytes(value if key != "A2" else PARTS["A3"])
    conflict = _call("inspect", bad)
    CHECK.assertEqual(conflict, {"missing": [], "wrong": ["A2"]})
    CHECK.assertEqual(_call("A2", bad / "A2"), "conflict")
    CHECK.assertEqual((bad / "A2").read_bytes(), PARTS["A3"])
    return {"before": initial, "after": after, "wrong_copy": conflict,
            "new": outcomes.count("new"), "same": outcomes.count("same")}


def run() -> dict:
    with TemporaryDirectory() as name:
        root = Path(name).resolve()
        return {"interruptions": _cuts(root), "controls": _controls(root), "late": _late(root)}


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(json.dumps(run(), sort_keys=True, indent=2))
    else:
        _child(sys.argv[1], Path(sys.argv[2]))
