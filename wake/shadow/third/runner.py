"""Trusted host for private sealed inputs and reproducible JSON-line consultations."""
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import sys

from world import commit, digest, encode, frame, gate

HERE = Path(__file__).resolve().parent
METHODS = ("stop", "single", "twin", "label", "same", "tagged", "removed",
           "cross", "reread", "lookup", "full")
FROZEN = ("world.py", "judge.py", "scoring.py", "runner.py", "preflight.py")


def sources():
    return {name: digest((HERE / name).read_bytes()) for name in FROZEN}


def snapshot(folder):
    return {p.name: (p.stat().st_mtime_ns, p.stat().st_mode, digest(p.read_bytes()))
            for p in folder.iterdir()}


@contextmanager
def client(room):
    before = snapshot(room)
    assert not before
    with subprocess.Popen([sys.executable, "-I", "-S", "-B", str(HERE / "judge.py")],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          cwd=room, env={}, text=True, encoding="utf-8") as proc:
        try:
            yield proc
        finally:
            proc.stdin.close()
            leftovers = proc.stdout.read()
            assert proc.wait() == 0 and not leftovers
            assert before == snapshot(room)


def send(p, obj):
    print(encode(obj).decode(), file=p.stdin, flush=True)
    line = p.stdout.readline()
    assert line, "checker closed"
    return json.loads(line)


def allowed(method, tick):
    if tick == 1:
        return {"lookup": "J", "reread": "I", "full": "J"}[method]
    return {"single": "A", "twin": "AB", "label": "AT", "same": "AB",
            "tagged": "AT", "removed": "A"}.get(method, "AI")


def execute(p, case, method):
    start = {"method": method, "query": case["query"], "model": case["model"]}
    output = send(p, start)
    turns = []
    streams = None
    while "read" in output:
        tick = len(turns)
        assert method != "stop" and tick <= 1
        assert output == {"at": tick, "read": list(allowed(method, tick))}
        pre, post = gate(case, tick)
        reply = {"at": tick, "before": pre}
        if pre == "ok":
            if streams is None:
                streams = commit(case)
            reply["data"] = {ch: frame(case, streams, ch, tick) for ch in output["read"]}
            reply["after"] = post
        turns.append(dict(request=output, reply=reply))
        output = send(p, reply)
        if pre != "ok" or post != "ok":
            assert output["decision"] == "unknown"
            assert output["reason"] == (pre if pre != "ok" else post)
    assert output.keys() == {"basis", "decision", "possible", "reason", "worlds"}
    assert output["decision"] in ("unknown", "use", "deny")
    assert (not turns) == (method == "stop")
    assert sum(len(t["reply"].get("data", {})) for t in turns) <= 3
    return dict(start=start, turns=turns, result=output)


def replay_once(room, cases, reverse=False):
    with client(room) as p:
        data = {}
        for item in (reversed(cases) if reverse else cases):
            assert item["id"] not in data
            methods = reversed(METHODS) if reverse else METHODS
            data[item["id"]] = {m: execute(p, item["scene"], m) for m in methods}
        return data


def run(batch, sealed, dest):
    if not __debug__:
        raise SystemExit("Enable assertions")
    assert sources() == json.loads((HERE / "frozen.json").read_bytes())
    manifest = json.loads((HERE / "manifest.json").read_bytes())
    assert manifest["generator"] == sources()["world.py"]
    seal = manifest[batch]
    before = (sealed.stat().st_mtime_ns, sealed.stat().st_mode, digest(sealed.read_bytes()))
    assert before[2] == seal["sha256"]
    cases = json.loads(sealed.read_bytes())
    assert len(cases) == seal["n"]
    dest.mkdir(mode=0o700)
    room = dest / "empty"
    room.mkdir(mode=0o700)
    passes = []
    for i in (1, 2):
        traces = replay_once(room, cases, reverse=(i == 2))
        data = encode(traces)
        (dest / f"pass{i}.json").write_bytes(data)
        passes.append(digest(data))
        assert before == (sealed.stat().st_mtime_ns, sealed.stat().st_mode, digest(sealed.read_bytes()))
    assert passes[0] == passes[1] and len(traces) == seal["n"]
    from scoring import score, summarize
    rows = score(cases, traces)
    summary = summarize(rows)
    by_seed = {prefix: summarize([r for r in rows if r["id"].startswith(prefix+".")])["all"]
               for prefix in sorted({r["id"].split(".")[0] for r in rows})}
    result = dict(batch=batch, sealed=seal, transcript=passes[0], passes=2, counts=summary,
                  by_seed=by_seed, rows=rows)
    (dest / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


if __name__ == "__main__":
    batch, root = sys.argv[1:]
    directory = Path(root).resolve()
    result = run(batch, directory / (batch+".sealed"), directory / batch)
    print(json.dumps(result["counts"]["all"]))
