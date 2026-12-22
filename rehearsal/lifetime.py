"""Does a checked guarantee need to survive *after* the operator gets a receipt?"""

import fcntl
import json
from contextlib import closing
from dataclasses import replace
from tempfile import TemporaryDirectory

from . import board
from .field import epoch, probe
from .session import LATE, open_session
from .world import Access


def migrate(path, *, cooperate):
    """Both migrations do the same DDL. Only one waits for registered writers."""
    with (path / "writers").open("rb") as gate:
        if cooperate:
            try:
                fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return False
        with closing(board.connect(path)) as db:
            db.execute("DROP INDEX once_per_request")
        return True


def race(cooperate, *, phase="queued"):
    timing = replace(LATE, resume_after=5, phase=phase)
    with (
        TemporaryDirectory() as folder,
        open_session(folder, timing, Access(False, True)) as site,
    ):
        version, passed = probe(site.path)
        if not passed or version != epoch(site.path):
            raise AssertionError("precondition should still hold")
        site.request("retry")
        if site.log != [("retry", "accepted")]:
            raise AssertionError("no committed response")
        if version != epoch(site.path):
            raise AssertionError("no change allowed up to the reply")
        changed = migrate(site.path, cooperate=cooperate)
        site.release()
        if not changed and not migrate(site.path, cooperate=cooperate):
            raise AssertionError("could not finish the migration after the writer left")
        return {
            "rehearsed": passed,
            "receipt": site.log[0][1],
            "changed_while_pending": changed,
            "after": epoch(site.path),
            "printed": site.finish()["copies"],
        }


def study():
    return {
        "uncoordinated": race(False),
        "exclusive": race(True),
        "before_registration": race(True, phase="pre_lock"),
    }


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, sort_keys=True))
