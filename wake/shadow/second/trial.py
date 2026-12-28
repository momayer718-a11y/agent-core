"""Run one offline batch in new private storage. Keep generated inputs outside the checker."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import secrets
import subprocess
import sys

from scenes import METHODS, SEEDS, DIRECTED, holdout, wire

HERE = Path(__file__).resolve().parent
WAIT = {"unknown:watermark", "unknown:gap"}
SOURCES = ("audit.py", "scenes.py", "score.py", "trial.py")


def dumps(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def frozen():
    return {f: checksum((HERE / f).read_bytes()) for f in SOURCES}


@contextmanager
def checker(folder):
    cmd = [sys.executable, "-I", "-S", "-B", str(HERE / "audit.py")]
    with subprocess.Popen(cmd, cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, encoding="utf-8", env={}) as p:
        try:
            yield p
        finally:
            p.stdin.close()
            assert p.stdout.read() == "" and p.wait() == 0


def exchange(p, line, after):
    assert "\n" not in line
    print(line, file=p.stdin, flush=True)
    reply = p.stdout.readline().strip()
    read = reply == "read"
    if read:
        print(dumps(after), file=p.stdin, flush=True)
        reply = p.stdout.readline().strip()
    assert reply.startswith(("use:", "deny:", "unknown:"))
    return reply, read


def observe(p, pair):
    message, after = pair
    verdict, read = exchange(p, dumps(message), after)
    assert read == message["allow"]
    if not read:
        assert message == {"allow": False} and verdict == "unknown:permission"
    elif not after:
        assert verdict == "unknown:revoked"
    return verdict


def run_checker(folder, source):
    results = []
    with source.open("r", encoding="utf-8") as data, checker(folder) as p:
        for line in data:
            initial, future = json.loads(line)
            first = {m: observe(p, initial[m]) for m in METHODS}
            path = [first["bound"]]
            for slot in future:
                if path[-1] not in WAIT:
                    break
                path.append(observe(p, slot))
            results.append([first, path])
    return results


def snapshot(folder):
    return {f.name: (f.stat().st_mtime_ns, f.stat().st_mode, checksum(f.read_bytes()))
            for f in folder.iterdir()}


def cases_for(batch, seeds):
    if batch == "directed":
        assert tuple(seeds) == SEEDS
    else:
        assert batch == "blind" and len(set(seeds)) == len(seeds) == 4
        assert not set(seeds).intersection(SEEDS)
    for i, seed in enumerate(seeds, 1):
        profiles = DIRECTED if batch == "directed" else list(holdout(seed))
        assert len(profiles) == 24
        for j, scene in enumerate(profiles, 1):
            yield f"{batch[0].upper()}{i}-{j:02d}", seed, scene


def check_twins(seed):
    def inputs(index, method):
        return dumps(wire(seed, DIRECTED[index-1], method, 0))
    for method in METHODS:
        assert inputs(1, method) == inputs(7, method)
    for method in ("single", "claim", "echo"):
        assert inputs(1, method) == inputs(4, method)
    assert inputs(1, "bound") != inputs(4, "bound")
    assert inputs(1, "pair") == inputs(6, "pair")
    assert inputs(1, "bound") != inputs(6, "bound")


def run(batch, seeds, folder):
    assert __debug__
    assert frozen() == json.loads((HERE / "freeze.json").read_text())
    cases = list(cases_for(batch, seeds))
    if batch == "directed":
        for seed in seeds:
            check_twins(seed)
    room = folder / "read"
    room.mkdir(mode=0o700)
    source = room / "inputs.jsonl"
    with source.open("x", encoding="utf-8") as out:
        for _, seed, scene in cases:
            first = {m: wire(seed, scene, m, 0) for m in METHODS}
            future = [wire(seed, scene, "bound", t) for t in range(1, 5)]
            print(dumps([first, future]), file=out)
    source.chmod(0o400)
    before = snapshot(room)
    passes = []
    for i in (1, 2):
        outputs = run_checker(room, source)
        (folder / f"pass{i}.json").write_text(dumps(outputs) + "\n")
        assert before == snapshot(room)
        assert len(outputs) == len(cases)
        passes.append(outputs)
    assert passes[0] == passes[1]
    from score import annotate, summarize
    rows = annotate(cases, passes[0])
    counts = summarize(rows)
    result = dict(batch=batch, seeds=seeds, input_sha256=before[source.name][2],
                  output_sha256=checksum(dumps(outputs).encode()), passes=2,
                  counts=counts, rows=rows)
    (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    for c in counts["intact"].values():
        assert not c["wrong_basis"]
    return result


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    batch, dest = sys.argv[1:]
    assert batch in ("directed", "blind")
    folder = Path(dest).resolve()
    folder.mkdir(mode=0o700)
    seeds = list(SEEDS) if batch == "directed" else [secrets.randbits(52) for _ in range(4)]
    (folder / "seeds.json").write_text(dumps(seeds) + "\n")
    result = run(batch, seeds, folder)
    print(json.dumps(result["counts"]["all"], indent=2))
