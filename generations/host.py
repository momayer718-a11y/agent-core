"""One local operator per world. Hosts can stop and restart the independent press."""

import argparse
import fcntl
import json
import sys
import time
from pathlib import Path

from . import city


def install(root):
    launcher = root / "floor" / "desk"
    if launcher.is_symlink():
        raise ValueError("launcher must be a regular file")
    if launcher.exists():
        launcher.chmod(0o700)
    launcher.write_text(
        f"""#!{sys.executable} -I
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,{str(Path(__file__).resolve().parents[1])!r})
from generations.client import main
main(Path(__file__).resolve().parents[1])
""",
        encoding="utf8",
    )
    launcher.chmod(0o500)


def serve(root):
    with (root / "operator.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        print("local press open", flush=True)
        while True:
            if city.drain(root):
                continue
            if (root / "stop").exists():
                (root / "stop").unlink()
                break
            time.sleep(0.15)


def observe(root):
    with city.db(root) as db:
        return {
            "issues": [
                dict(row)
                for row in db.execute("SELECT issue,closed FROM issues ORDER BY issue")
            ],
            "operations": [
                dict(row)
                for row in db.execute(
                    "SELECT issue,actor,command,count(*) AS n FROM actions GROUP BY issue,actor,command ORDER BY issue,actor,command"
                )
            ],
            "queue": [
                dict(row)
                for row in db.execute(
                    "SELECT issue,count(receipt) AS printed FROM spool GROUP BY issue"
                )
            ],
        }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument(
        "command",
        choices=("init", "start", "serve", "close", "stop", "status", "install"),
    )
    ap.add_argument("--prior", type=Path)
    ap.add_argument("--seats", nargs="+")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--count", type=int)
    ap.add_argument("--linked", action="store_true")
    args = ap.parse_args()
    root = args.root.resolve()
    if args.command == "init":
        city.init(root, args.prior)
        install(root)
    if args.command == "start":
        doc = city.start(root, args.seats, args.seed, args.count, args.linked)
        print(doc["issue"], doc["stock"])
    if args.command == "serve":
        serve(root)
    if args.command == "stop":
        (root / "stop").touch()
    if args.command == "close":
        print("closed", city.close(root))
    if args.command == "status":
        print(json.dumps(observe(root)))
    if args.command == "install":
        install(root)


if __name__ == "__main__":
    main()
