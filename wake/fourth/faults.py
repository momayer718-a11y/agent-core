"""Corrupt disposable copies only. Exercise the aggregate checker, then check the restored copy."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check(target, failure=None):
    r = subprocess.run([sys.executable, "-B", "wake/fourth/verify.py", "--check-only"],
                       cwd=target, capture_output=True, text=True, timeout=120)
    if failure is None:
        require(r.returncode == 0 and "Inventory and published counts checked" in r.stdout, r.stderr)
    else:
        require(r.returncode != 0 and "FAIL " + failure in r.stderr, (failure, r.stderr[-400:]))


def encoded(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def main():
    check(ROOT)
    with TemporaryDirectory() as tmp:
        temp = Path(tmp)
        folders = ["wake/fourth"] + [f"wake/lab{i:02}/fourth" for i in range(7, 12)]
        full = (HERE / "engineering.py").is_file()
        if full:
            folders += [f"wake/{name}/fourth" for name in ("application", "shadow", "transfer")]
        for folder in folders:
            shutil.copytree(ROOT / folder, temp / folder)
        check(temp)
        index = temp / "wake/fourth/files.json"
        manifest = index.read_bytes()
        attempted = []

        def change(tag, subpath, alter, reason, update=False):
            path = temp / "wake" / subpath
            old = path.read_bytes() if path.exists() else None
            new = alter(old)
            require(new != old, tag)
            try:
                if new is not None:
                    path.write_bytes(new)
                else:
                    path.unlink()
                if update:
                    doc = json.loads(manifest)
                    doc["00"][subpath.removeprefix("fourth/")] = hashlib.sha256(new).hexdigest()
                    index.write_bytes(encoded(doc))
                check(temp, reason)
                attempted.append(tag)
            finally:
                if old is None:
                    path.unlink()
                else:
                    path.write_bytes(old)
                index.write_bytes(manifest)

        for filename, why in [("fourth/readout/moves.jsonl", "00"), ("lab08/fourth/unit/PLAN.md", "08"),
                              ("lab10/fourth/free/openings.jsonl", "10"), ("fourth/rows/source/lock1.json", "00")]:
            change("missing "+filename, filename, lambda data: None, "File list differs: "+why)
        change("extra", "fourth/unlisted.txt", lambda data: b"extra", "File list differs: 00")
        for file, label in [("lab09/fourth/moves.jsonl", "09/moves.jsonl"),
                            ("fourth/change_past.html", "00/change_past.html"),
                            ("fourth/choice.json", "00/choice.json")]:
            change("truncated "+file, file, lambda data: data[:-10], "Changed: "+label)
        change("duplicate key", "fourth/files.json", lambda data: b'{"00":{},'+data[1:], "Duplicate key 00")

        # Change a file and refresh its single local digest to exercise the next layer of checks.
        def mutate_row(data, kind):
            rows = data.splitlines(keepends=True)
            v = json.loads(rows[0])
            if kind == "duplicate":
                rows[0] = rows[1]
            elif kind == "missing":
                rows.pop()
            else:
                v[kind] = False
                rows[0] = encoded(v).replace(b"\n", b"") + b"\n"
            return b"".join(rows)
        for kind in ("duplicate", "missing", "returned", "sealed"):
            change(kind, "fourth/readout/moves.jsonl", lambda data: mutate_row(data, kind),
                   "Seats: readout" if kind == "missing" else "Visit: readout/1", True)
        change("changed first phase", "fourth/rows/moves.jsonl", lambda data: data+b" ",
               "Frozen content: rows", True)

        def change_summary(data, field):
            obj = json.loads(data)
            if field == "history":
                obj["studies"]["09"]["commits"].reverse()
            elif field == "counts":
                obj["calls"]["10"] += 1
            else:
                obj["findings"]["readout_remade_DZ"].reverse()
            return encoded(obj)
        for kind, reason in [("history", "Registration/history: 09"), ("counts", "Call ledger"),
                             ("claim", "Summary and evidence differ")]:
            change(kind, "fourth/summary.json", lambda data: change_summary(data, kind), reason, True)
        if full:
            change("missing engineering", "transfer/fourth/moves.jsonl", lambda data: None, "File list differs: E3")
        else:
            dest = temp / "wake/transfer/fourth"
            dest.mkdir(parents=True)
            check(temp, "Engineering directory in research")
            dest.rmdir()
            attempted.append("engineering scope")
        check(temp)
        require(len(attempted) == 18, "test count")
        print("PASS", len(attempted), "altered copies rejected. Clean and restored copies passed.")


if __name__ == "__main__":
    main()
