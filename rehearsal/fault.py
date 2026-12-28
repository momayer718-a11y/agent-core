"""Stop a child at a SQL trace point. Never manufacture a client response."""

import json
import os
import select
import signal
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

from . import board

ROOT = Path(__file__).resolve().parents[1]
PHASES = ("pre_lock", "queued", "inserted", "committed")


def child(folder, phase, notify):
    arrived = False
    committed = False

    def pause(point):
        nonlocal arrived
        if point == phase and not arrived:
            arrived = True
            os.write(notify, b"+")
            if os.read(0, 1) != b"+":
                os._exit(43)

    def trace(sql):
        nonlocal committed
        verb = sql.split()[0].upper()
        point = {"BEGIN": "queued", "COMMIT": "inserted"}.get(verb)
        if committed and verb == "SELECT":
            point = "committed"
        if verb == "COMMIT":
            committed = True
        pause(point)

    def install(frame, event, value):
        if (
            event == "return"
            and frame.f_code is board.connect.__code__
            and value is not None
        ):
            pause("pre_lock")
            value.set_trace_callback(trace)
            sys.setprofile(None)

    message, permit = json.loads(sys.stdin.buffer.readline())
    sys.setprofile(install)
    answer = board.publish(folder, message, permit=permit)
    print(json.dumps(answer), flush=True)


def release(proc):
    response, _ = proc.communicate(input=b"+", timeout=8)
    if proc.returncode:
        raise RuntimeError("submission failed")
    return json.loads(response)


def crash(proc):
    proc.kill()
    proc.wait(timeout=8)
    if proc.returncode != -signal.SIGKILL:
        raise RuntimeError("child not killed at requested barrier")


@contextmanager
def stalled(folder, message, phase, *, permit=None):
    if phase not in PHASES:
        raise ValueError("unsupported barrier")
    r, w = os.pipe()
    try:
        p = subprocess.Popen(
            [sys.executable, "-B", "-m", "rehearsal.fault", str(folder), phase, str(w)],
            cwd=ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            pass_fds=(w,),
        )
    except OSError:
        os.close(r)
        raise
    finally:
        os.close(w)
    try:
        p.stdin.write((json.dumps([message, permit]) + "\n").encode("ascii"))
        p.stdin.flush()
        if not select.select([r], [], [], 10)[0] or os.read(r, 1) != b"+":
            raise RuntimeError("missed SQL barrier")
        if select.select([p.stdout], [], [], 0.015)[0] or p.poll() is not None:
            raise RuntimeError("client response did not time out")
        yield p
    finally:
        os.close(r)
        if p.poll() is None:
            p.kill()
        p.wait(timeout=8)
        p.stdin.close()
        p.stdout.close()


def print_once(folder, message, destination):
    result = subprocess.run(
        [sys.executable, "-B", "-m", "rehearsal.board"],
        cwd=ROOT,
        input=json.dumps(
            [str(folder), message["slot"], message["revision"], str(destination)]
        ),
        capture_output=True,
        text=True,
        check=True,
        timeout=8,
    )
    return json.loads(result.stdout)


if __name__ == "__main__":
    child(sys.argv[1], sys.argv[2], int(sys.argv[3]))
