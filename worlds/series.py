"""Host only. Bind a fresh entrance to one state, then retire it."""
import hashlib
import json
from pathlib import Path
import random
import shutil
import sqlite3
import subprocess
import sys


def seed(i, stream):
    token = f"gap-series-v1/{i}/{stream}".encode()
    return int.from_bytes(hashlib.sha256(token).digest()[:8], "big") or 1


def entries(i):
    names = [f"w{seed(i,k):016x}"[:9] for k in ("root", "left", "right")]
    if random.Random(seed(i,"side")).randrange(2):
        names[1:] = names[1:][::-1]
    return names


def setup(base, i, stage):
    a, b, c = entries(i)
    if stage == "first":
        jobs = [(a, "-", "A", 20, seed(i, "map"))]
    elif stage == "pair":
        if (base / "door" / a).exists():
            raise ValueError("Retire parent first")
        jobs = [(b, a, "B", 12, 0), (c, a, "B", 12, seed(i,"shuffle"))]
    else:
        raise ValueError(stage)
    for lane, parent, mode, n, key in jobs:
        script = Path(__file__).with_name("teeth.py")
        subprocess.run([sys.executable, "-B", script, base / "private", lane, "start",
                        parent, mode, str(n), str(key)], check=True)
        shutil.copyfile(script, base / "door" / lane)
        print(i, mode, lane)


def retire(base, lane):
    with sqlite3.connect((base / "private/events.db").as_uri()+"?mode=ro", uri=True) as con:
        records = con.execute("SELECT action,state FROM log WHERE lane=? ORDER BY rowid", (lane,)).fetchall()
    if not records:
        raise ValueError(lane)
    state = json.loads(records[-1][1])
    print(lane, state["score"], "left", state["left"], "moves", len(records)-1)
    (base / "door" / lane).unlink()


if __name__ == "__main__":
    import os
    os.umask(0o077)
    base = Path(sys.argv[1]).resolve()
    stage = sys.argv[2]
    for token in sys.argv[3:]:
        if stage == "retire":
            retire(base,token)
        else:
            setup(base,int(token),stage)
