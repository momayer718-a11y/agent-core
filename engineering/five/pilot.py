"""Synthetic work driven by two local processes and checked with the released CLI."""

from collections import Counter, defaultdict
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import os
import subprocess as sp
import sys

from streak import blocks, change, work, operate, outcome, measure

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONDITIONS = ("fresh-aligned", "lasting-aligned", "lasting-offset")


@contextmanager
def process(folder):
    cmd = [sys.executable, "-I", "-S", "-B", str(HERE / "worker.py")]
    p = sp.Popen(cmd, cwd=folder, env={}, text=True, stdin=sp.PIPE, stdout=sp.PIPE)
    try:
        yield p
        p.stdin.close()
        assert p.wait(timeout=60) == 0 and not p.stdout.read()
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
        p.stdin.close()
        p.stdout.close()


def run_pair(waves, kind, tmp):
    # No absolute time or completion order is sent across the two pipes.
    records, memory, digest = [], [[], []], sha256()
    with process(tmp) as left, process(tmp) as right:
        for arrivals, first, fee in waves:
            workers = [left, right]
            for p in workers:
                print("arrival", file=p.stdin, flush=True)
            moves = [int(p.stdout.readline()) for p in workers]
            assert moves == [change(h) for h in memory]
            digest.update(bytes(moves))
            sends = [j[0] + max(j[1], act) for j, act in zip(arrivals, moves, strict=True)]
            pair = []
            for s, (a, prep, demand, _) in enumerate(arrivals):
                start = sends[s]
                if sends[0] == sends[1]:
                    start += fee + int(kind == "gate" and s != first)
                done = start + demand
                pair.append((a, prep, sends[s], start, done))
                entry = sends[s] - a, done - a
                print(*entry, file=workers[s].stdin, flush=True)
                memory[s] = memory[s][-15:] + [entry]
            records.append(tuple(pair))
    assert records == operate(waves, kind, "range")
    return records, digest.hexdigest()


def bundle(old, trial, kind):
    jobs, ready, events = {}, {}, []
    for arm, rows in (("base", old), ("trial", trial)):
        for i, row in enumerate(rows, 1):
            for side, (a, prep, sent, start, done) in zip("ab", row, strict=True):
                k = side + str(i)
                assert jobs.setdefault(k, [side, a, done - start, 4]) == [
                    side,
                    a,
                    done - start,
                    4,
                ]
                assert ready.setdefault(k, a + prep) == a + prep
                events.append(dict(arm=arm, id=k, times=[sent, start, done], seen=done))
    return dict(
        jobs=jobs,
        ready=ready,
        capacity=1 if kind == "gate" else 2,
        events=sorted(events, key=lambda x: x["seen"]),
    )


def cli(folder, *args):
    if (ROOT / "corework/balance.py").is_file():
        cmd = [sys.executable, "-B", "-m", "corework"]
        env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONNOUSERSITE="1")
    else:
        cmd = [str(Path(sys.executable).with_name("core"))]
        env = os.environ
    return json.loads(sp.check_output([*cmd, *map(str, args)], cwd=folder, env=env, timeout=60))


def write(folder, filename, data):
    (folder / filename).write_text(json.dumps(data))
    return filename


def replay(folder, case, stop, old, fresh):
    # Move only the last receipt to the next intake. Its physical completion is fixed.
    with TemporaryDirectory(dir=folder) as buf:
        root = Path(buf)
        work = {k: v for k, v in case.items() if k != "events"}
        a = cli(root, "open-balance", "book", write(root, "jobs.json", work))
        early, extra = case["events"][:-1], case["events"][-1:]
        b = cli(
            root,
            "extend-balance",
            "book",
            write(root, "part.json", early),
            "--at",
            a["checkpoint"],
            "--before",
            stop - 1,
        )
        d = cli(
            root,
            "extend-balance",
            "book",
            write(root, "end.json", extra),
            "--at",
            b["checkpoint"],
            "--before",
            stop,
        )
        assert (
            cli(root, "audit-balance", "book", "--check", b["checkpoint"], "--cut", stop - 1)[
                "view"
            ]
            == old
        )
        assert cli(root, "audit-balance", "book", "--check", d["checkpoint"])["view"] == fresh


def conflicts(trace, know):
    # Independent enumeration by arrival order. Successive jobs never overlap on one side.
    out = []
    for depth in range(17):
        buckets = defaultdict(list)
        for j in range(2):
            past = []
            for row in trace:
                a, prep, sent, _, done = row[j]
                if not know or not prep:
                    sig = tuple(past[-depth:]) if depth else ()
                    buckets[sig].append(int(sent > a))
                past.append((sent - a, done - a))
        out.append(sum(min(v.count(0), v.count(1)) for v in buckets.values()))
    return out


def one(tmp, seed, kind, cond, *, emit=False):
    pace, mode = cond.split("-")
    waves = work(blocks(seed)[pace], kind, mode)
    old = operate(waves, kind, "now")
    new, moves = run_pair(waves, kind, tmp)
    case = bundle(old, new, kind)
    if emit:
        return case
    last = case["events"][-1]
    stop = last["seen"] + 2
    last["seen"] += 1
    token = write(tmp, "pair.json", case)
    early = cli(tmp, "balance", token, "--before", stop - 1)
    assert early["state"] == "incomplete" and early["verdict"] is None
    assert early["received"] == 383 and early["bounds"][last["arm"]]["missing"] == [last["id"]]
    answer = cli(tmp, "balance", token, "--before", stop)
    assert answer["state"] == "complete" and not answer["execution_authorized"]
    if seed == 63001:
        replay(tmp, case, stop, early, answer)
    masked = {k: v for k, v in case.items() if k != "ready"}
    blind = cli(tmp, "balance", write(tmp, "masked.json", masked), "--before", stop)
    assert blind["verdict"] == answer["verdict"]
    at16 = {}
    for arm, trace in (("base", old), ("trial", new)):
        side = answer["arms"][arm]
        assert side["end"] == max(item[-1] for row in trace for item in row)
        for j, name in enumerate("ab"):
            all_cost = []
            for i, pair in enumerate(trace, 1):
                a, _, sent, start, done = pair[j]
                all_cost.append(done - a)
                k = name + str(i)
                x = side["by_job"][k]
                assert x == dict(
                    outside=sent - a,
                    queue=start - sent,
                    service=done - start,
                    total=done - a,
                    late=done - a > 4,
                )
            assert side["by_side"][name] == dict(
                total=sum(all_cost), worst=max(all_cost), late=sum(x > 4 for x in all_cost)
            )
        for named, know, observed in (("true", True, answer), ("omitted", False, blind)):
            curve = observed["arms"][arm]["history"]["curve"]
            predicted = conflicts(trace, know)
            assert [r["min_disagreements"] for r in curve] == predicted
            if arm == "trial":
                at16[named] = predicted[-1]
    assert at16["true"] == 0
    estimates = outcome(measure(old, 0, 96), measure(new, 0, 96))
    v = answer["verdict"]
    assert v["net"] == estimates["saved"] and v["joint"] == estimates["joint"]
    assert v["clean_joint"] == estimates["clean"] and bool(v["harmed"]) == estimates["harmed"]
    for i, (left, right) in enumerate(zip(old, new, strict=True), 1):
        for j, side in enumerate("ab"):
            assert answer["delta"]["delta"][side + str(i)] == right[j][-1] - left[j][-1]
    return dict(
        seed=seed, intentions=moves, evidence=answer["evidence"], conflicts=at16, **estimates
    )


def over(tmp):
    jobs = dict(a=["a", 0, 1, 4], b=["b", 0, 1, 4])
    events = [
        dict(arm=arm, id=k, times=[0, 3, 4], seen=4) for arm in ("base", "trial") for k in jobs
    ]
    bad = dict(capacity=1, jobs=jobs, events=events)
    r = cli(tmp, "balance", write(tmp, "bad.json", bad), "--before", 5)
    assert r["state"] == "over_capacity" and r["verdict"] is None
    for x in r["occupancy"].values():
        assert x["first"] == 3 and x["witness"] == ["a", "b"]
    return True


def sample(tmp):
    result = {}
    for kind in ("gate", "dock"):
        for condition in CONDITIONS:
            counts = Counter()
            examples = []
            for n in range(63001, 63013):
                row = one(tmp, n, kind, condition)
                counts.update(
                    {
                        k: row[k]
                        for k in ("joint", "clean", "harmed", "days", "held", "slower", "saved")
                    }
                )
                counts["unexplained"] += row["conflicts"]["omitted"]
                counts["appear_inconsistent"] += int(row["conflicts"]["omitted"] > 0)
                examples.append(row)
            result[kind + "-" + condition] = dict(sums=counts, days=examples)
    return dict(overload=over(tmp), cases=result)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    op = parser.add_mutually_exclusive_group()
    op.add_argument("--check", action="store_true")
    op.add_argument("--example", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as td:
        folder = Path(td)
        if args.example:
            print(
                json.dumps(one(folder, 63001, "gate", "lasting-aligned", emit=True), indent=2)
            )
        else:
            result = sample(folder)
            if args.check:
                assert result == json.loads((HERE / "pilot.json").read_bytes())
                print(
                    "72 paired trials, 144 workers, 6 book replays and over-capacity guard passed"
                )
            else:
                print(json.dumps(result, sort_keys=True, indent=2))
