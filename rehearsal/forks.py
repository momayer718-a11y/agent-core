"""When does a real database copy give a misleading rehearsal?"""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_core import sha

from . import board, fault
from .session import BULLETIN, OLD, exact


def copy_database(source, destination):
    destination.mkdir(mode=0o700)
    (destination / "writers").touch()
    with (
        closing(board.connect(source)) as src,
        closing(board.connect(destination)) as dst,
    ):
        src.backup(dst)


def check(path):
    view = board.inspect(path, BULLETIN["slot"])
    if view["busy"]:
        return "wait"
    return "done" if any(exact(row, BULLETIN) for row in view["rows"]) else "retry"


def apply(path, choice):
    if choice == "retry":
        return board.publish(path, BULLETIN)
    if choice == "done":
        return None
    raise ValueError("not executable")


def effects(path):
    dest = Path(path) / "print"
    names = fault.print_once(path, BULLETIN, dest)
    if sorted(names) != sorted(f.name for f in dest.iterdir()):
        raise AssertionError("print inventory")
    if any(
        (dest / name).read_bytes() != BULLETIN["body"].encode("utf-8") for name in names
    ):
        raise AssertionError("different contents")
    return len(names)


def experiment(*, recheck, unique, ending="commit", phase="queued"):
    if ending not in ("commit", "crash"):
        raise ValueError("unknown ending")
    with TemporaryDirectory() as root:
        live, branch = Path(root, "live"), Path(root, "fork")
        board.create(live, unique=unique)
        board.publish(live, OLD)
        with fault.stalled(live, BULLETIN, phase) as worker:
            copy_database(live, branch)
            before = board.read(live, BULLETIN["slot"])
            if before != board.read(branch, BULLETIN["slot"]):
                raise AssertionError("initial observations must match")
            condition_on_live = check(live)
            proposal = check(branch)
            apply(branch, proposal)
            fork_count = effects(branch)
            # A branch without a writer is missing a causal part of this situation.
            # The replay arm deliberately ignores the live gate observed by the host.
            choice = condition_on_live if recheck else proposal
            blocked = False
            if choice != "wait":
                try:
                    apply(live, choice)
                except sqlite3.OperationalError as exc:
                    if exc.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                        raise
                    blocked = True
            if ending == "crash":
                fault.crash(worker)
            else:
                fault.release(worker)
            if choice == "wait":
                choice = check(live)
                apply(live, choice)
            live_count = effects(live)
            return {
                "busy_on_apply": blocked,
                "before": sha(before),
                "observed_at_fork": proposal,
                "observed_on_live": condition_on_live,
                "action_on_live": choice,
                "fork_files": fork_count,
                "live_files": live_count,
            }


def study():
    return {
        f"{end}_{'unique' if unique else 'plain'}_{'recheck' if check_live else 'copy'}": experiment(
            ending=end, unique=unique, recheck=check_live
        )
        for end in ("commit", "crash")
        for unique in (False, True)
        for check_live in (False, True)
    }


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, sort_keys=True))
