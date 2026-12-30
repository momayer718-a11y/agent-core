"""Pressure-only selector, independent station and a separate CLI reader."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


def write(value):
    print(json.dumps(value, separators=(",", ":")), flush=True)


def select():
    a = [0] * 8
    b = [0] * 8
    shared = 0
    stream = iter(sys.stdin)
    for message in stream:
        i, j = json.loads(message)
        w = 2 if a[i] + b[j] + shared > 2 else 0
        write(w)
        elapsed = json.loads(next(stream))
        assert type(elapsed) is int and 0 <= elapsed <= 32
        shared += elapsed * (1 - w)
        a[i] += elapsed * (1 - w)
        b[j] += elapsed * (1 - w)
        write(True)


def station():
    for message in sys.stdin:
        t, c, w = json.loads(message)
        start = {}
        line = []
        free = c
        for tick in range(32):
            if tick == 8:
                if t + w == 8:
                    line.append("reset")
                line.append("B")
            if tick == t + w:
                line.append("A")
            if line and tick >= free:
                start[line.pop(0)] = tick
                free = tick + 2
        write(
            [t, w, t + w, start["A"], start["A"] + 2, 8, start["B"], start["B"] + 2, c]
        )


def ask(child, packet):
    child.stdin.write(json.dumps(packet) + "\n")
    child.stdin.flush()
    reply = child.stdout.readline()
    if not reply:
        raise RuntimeError("unexpected close")
    return json.loads(reply)


def run():
    if (HERE.parents[1] / "corework/precedent.py").is_file():
        sys.path.insert(0, str(HERE.parents[1]))
    import corework
    from corework.precedent import review

    from bridges import pack, records

    data = list(records(85001, "contacts"))
    with TemporaryDirectory() as temp:
        root = Path(temp)
        env = dict(PATH=os.defpath, HOME=temp, TMPDIR=temp, LC_CTYPE="en_US.UTF-8")

        def child(role):
            return subprocess.Popen(
                [sys.executable, "-I", "-B", str(HERE / "processes.py"), role],
                env=env,
                cwd=root,
                text=True,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            )

        stream = []
        with child("selector") as actor, child("station") as service:
            for job, expected, old, now in data:
                w = ask(actor, job)
                assert type(w) is int and w == expected
                result = ask(service, [old[0], old[8], w])
                assert result == list(old if w else now)
                delay = result[3] - result[2]
                assert ask(actor, delay) is True
                stream.append([list(job), w, delay])
            for proc in (actor, service):
                proc.stdin.close()
                assert proc.wait(timeout=60) == 0 and not proc.stdout.read()
        case, _ = pack(data, ["left_pad", "right_pad"], "contacts")
        late = next(
            e for e in case["events"] if e["kind"] == "pair" and e["id"] == "r9"
        )
        case["events"].remove(late)
        late["seen"] = 4096
        case["events"].append(late)

        def send(file, body):
            (root / file).write_text(json.dumps(body), encoding="utf8")

        send("plan.json", case["plan"])
        send("first.json", case["events"][:-1])
        send("late.json", [late])
        env.update(PYTHONPATH=str(Path(corework.__file__).resolve().parents[1]))

        def cli(*args):
            return json.loads(
                subprocess.check_output(
                    [sys.executable, "-B", "-m", "corework", *args],
                    env=env,
                    cwd=root,
                    timeout=120,
                )
            )

        opened = cli("open-precedent", "local", "plan.json")
        pin = opened["checkpoint"]
        seen = []
        details = []
        for cut, path in ((4096, "first.json"), (4097, "late.json")):
            ticket = cli(
                "extend-precedent", "local", path, "--at", pin, "--before", str(cut)
            )
            pin = ticket["checkpoint"]
            row = cli("audit-precedent", "local", "--check", pin, "--focus", "r128")
            assert row["view"] == review(case, cut, focus="r128")
            seen.append(row["view"]["received"])
            p = row["view"]["rows"][0]["prior"]
            details.append(
                {
                    "available": len(p["usable"]),
                    "state": p["state"],
                    "pending": p["pending"],
                    "clash": p["clash"],
                }
            )
            if cut == 4096:
                prior = row
        assert (
            cli(
                "audit-precedent",
                "local",
                "--cut",
                "4096",
                "--check",
                prior["checkpoint"],
                "--focus",
                "r128",
            )
            == prior
        )
        assert (
            seen == [511, 512]
            and details[0]["pending"] == ["r9"]
            and not details[1]["pending"]
        )
        return {
            "messages": len(stream),
            "history": hashlib.sha256(
                json.dumps(stream, separators=(",", ":")).encode()
            ).hexdigest(),
            "straight": sum(w == 0 for _, w, d in stream),
            "pressure": sum(d for _, w, d in stream),
            "received": seen,
            "cuts": details,
        }


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable checks")
    p = argparse.ArgumentParser()
    p.add_argument("role", choices=["selector", "station"], nargs="?")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    if a.role == "selector":
        select()
    elif a.role == "station":
        station()
    else:
        result = run()
        if a.check:
            assert json.loads((HERE / "processes.json").read_text()) == result
            print("isolated pressure selector, queue and handoff verified")
        else:
            print(json.dumps(result, sort_keys=True, indent=2))
