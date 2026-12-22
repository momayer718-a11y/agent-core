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


def demand(root, enabled):
    """Switch a quiescent world. No background job or recurring model call."""
    with (root / "operator.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        marker = root / "on-demand"
        if enabled:
            marker.touch()
        else:
            marker.unlink(missing_ok=True)


def pump(root, *, if_enabled=False):
    """One live caller drains all pending publications, including interrupted ones."""
    if if_enabled and not (root / "on-demand").is_file():
        return 0
    with (root / "operator.lock").open("a") as lock:
        fcntl.flock(
            lock, fcntl.LOCK_EX if if_enabled else fcntl.LOCK_EX | fcntl.LOCK_NB
        )
        n = 0
        while city.drain(root):
            n += 1
        return n


def serve(root):
    with (root / "operator.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (root / "on-demand").is_file():
            raise ValueError("choose manual mode before starting a press")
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
            "mode": "on-demand" if (root / "on-demand").exists() else "manual",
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
        choices=(
            "init",
            "start",
            "serve",
            "close",
            "stop",
            "status",
            "install",
            "demand",
            "manual",
            "drain",
            "verify",
        ),
    )
    ap.add_argument("--prior", type=Path)
    ap.add_argument("--seats", nargs="+")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--count", type=int)
    ap.add_argument("--linked", action="store_true")
    ap.add_argument("--overlap", action="store_true")
    args = ap.parse_args()
    root = args.root.resolve()
    if args.command != "init" and not (root / "world.sqlite").is_file():
        ap.error("no world at this path")
    if args.command == "init":
        city.init(root, args.prior)
        install(root)
    if args.command == "verify":
        from .study import inspect

        report = observe(root)
        results = [inspect(root, r["issue"]) for r in report["issues"] if r["closed"]]
        print(
            json.dumps(
                {
                    "verified": [r["issue"] for r in results],
                    "open": [r["issue"] for r in report["issues"] if not r["closed"]],
                    "printed": sum(len(r["editions"]) for r in results),
                }
            )
        )
    if args.command in ("demand", "manual"):
        demand(root, args.command == "demand")
    if args.command == "drain":
        print("printed", pump(root))
    if args.command == "start":
        if not args.seats or args.count is None or args.seed is None:
            ap.error("start needs --seats, --count and --seed")
        doc = city.start(
            root, args.seats, args.seed, args.count, args.linked, overlap=args.overlap
        )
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
