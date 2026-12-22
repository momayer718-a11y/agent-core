"""The writer can be admitted before it acquires its first application lock."""

import json
from tempfile import TemporaryDirectory

from . import board, fault
from .field import decide
from .forks import effects
from .session import BULLETIN, OLD, Schedule, open_session
from .world import Access


def original():
    with (
        TemporaryDirectory() as path,
        open_session(path, Schedule("pre_lock", False, 4), Access(True, False)) as room,
    ):
        decision = decide(room, "operator")
        return {"log": room.log, "decision": decision, "files": room.finish()["copies"]}


def handover(*, old_first, phase="pre_lock"):
    with TemporaryDirectory() as folder:
        board.create(folder, unique=False)
        board.publish(folder, OLD)
        old = board.issue(folder, BULLETIN)
        with fault.stalled(folder, BULLETIN, phase, permit=old) as p:
            first_view = board.inspect(folder, BULLETIN["slot"])
            replacement = board.issue(folder, BULLETIN)
            if old_first:
                old_result = fault.release(p)
            new_result = board.publish(folder, BULLETIN, permit=replacement)
            if not old_first:
                old_result = fault.release(p)
            return {
                "busy": first_view["busy"],
                "old": old_result.get("error", "posted"),
                "new": new_result.get("error", "posted"),
                "files": effects(folder),
            }


def rollback(phase):
    with TemporaryDirectory() as folder:
        board.create(folder, unique=False)
        grant = board.issue(folder, BULLETIN)
        with fault.stalled(folder, BULLETIN, phase, permit=grant) as p:
            fault.crash(p)
        replacement = board.issue(folder, BULLETIN)
        if replacement is not None:
            board.publish(folder, BULLETIN, permit=replacement)
        return {"issued_again": replacement is not None, "files": effects(folder)}


def study():
    return {
        "no_gate": original(),
        "registered_before_dispatch": {
            f"{phase}_{order}": handover(old_first=order == "old", phase=phase)
            for phase in ("pre_lock", "queued")
            for order in ("old", "new")
        },
        "crash": {phase: rollback(phase) for phase in fault.PHASES},
    }


if __name__ == "__main__":
    print(json.dumps(study(), sort_keys=True, indent=2))
