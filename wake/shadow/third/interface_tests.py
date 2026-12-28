"""Exercise the public JSON-line interface with malformed and contradictory evidence."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from runner import HERE, client, execute, send
from world import design, encode, scene


def example(log):
    inputs = [log["start"]] + [t["reply"] for t in log["turns"]]
    outputs = [t["request"] for t in log["turns"]] + [log["result"]]
    return (b"".join(encode(v) + b"\n" for v in inputs),
            b"".join(encode(v) + b"\n" for v in outputs))


def changes(start, first):
    def altered():
        return deepcopy(first)
    def edit(key, value):
        x = altered()
        x["data"]["I"][key] = value
        return x
    yield "unexpected-label", first | {"fact": "once"}, "invalid"
    yield "wrong-tick", first | {"at": 1}, "invalid"
    yield "reply-without-grant", first | {"before": "denied"}, "invalid"
    yield "absent-final-check", {k: v for k, v in first.items() if k != "after"}, "invalid"
    yield "revoked", first | {"after": "denied"}, "denied"
    yield "scope-changed", first | {"after": "changed"}, "changed"
    yield "wrong-channel", first | {"data": {"A": first["data"]["A"], "B": None}}, "invalid"
    yield "missing-channel", first | {"data": {"A": first["data"]["A"]}}, "invalid"
    yield "wrong-job", edit("job", start["query"]["job"]+1), "invalid"
    for i, field in enumerate(("partition", "generation", "start", "end")):
        x = altered()
        x["data"]["I"]["scope"][i] += 1
        yield "wrong-" + field, x, "invalid"
    for name, closed in (("slot-duplicate", [[1, None], [1, None]]),
                         ("slot-conflict", [[1, None], [1, start["query"]["expected"]]]),
                         ("slot-bool", [[True, None]]), ("outside-slot", [[5, None]]),
                         ("broken-slot", [[2]]), ("result-bool", [[2, True]])):
        yield name, edit("closed", closed), "invalid"
    yield "unclosed-slots", edit("closed", []), "ambiguous"
    yield "lost-source", first | {"data": dict(A=first["data"]["A"], I=None)}, "ambiguous"
    x = altered()
    x["data"]["I"]["scope"][-1] = 3
    x["data"]["I"]["closed"].pop()
    yield "old-window", x, "ambiguous"


def exercise(room, log):
    lines, expected = example(log)
    cmd = [sys.executable, "-I", "-S", "-B", str(HERE / "judge.py")]
    def cli(data):
        out = subprocess.run(cmd, input=data, capture_output=True, check=True, cwd=room, env={})
        assert not out.stderr
        return [json.loads(line) for line in out.stdout.splitlines()]
    assert cli(lines) == [json.loads(x) for x in expected.splitlines()]
    issues = {}
    with client(room) as p:
        clean = scene(8093, design("+..."))
        control = execute(p, clean, "cross")
        start, first = control["start"], control["turns"][0]["reply"]
        for name, frame, expected_reason in changes(start, first):
            assert send(p, start) == {"at": 0, "read": ["A", "I"]}
            result = send(p, frame)
            assert result["decision"] == "unknown" and result["reason"] == expected_reason, name
            issues[name] = result["reason"]
            assert execute(p, clean, "cross") == control
        recovered = len(issues)
        # Each of the three roots supplies a different, complete history.
        assert send(p, dict(start, method="full"))["read"] == ["A", "I"]
        conflicting = deepcopy(first)
        conflicting["data"]["I"]["closed"][0][1] = None
        assert send(p, conflicting) == {"at": 1, "read": ["J"]}
        third = deepcopy(first["data"]["A"])
        third["badge"] = "state"
        third["closed"][0][1] = start["query"]["expected"] + 1
        out = send(p, dict(at=1, before="ok", after="ok", data={"J": third}))
        assert out["decision"] == "unknown" and out["reason"] == "conflict" and out["worlds"] == 0
        issues["incompatible-roots"] = out["reason"]
        assert send(p, dict(start, method="tagged"))["read"] == ["A", "T"]
        t = dict(first["data"]["A"], badge="commit")
        out = send(p, dict(first, data={"A": first["data"]["A"], "T": t}))
        assert out["decision"] == "unknown" and out["worlds"] == 81
        issues["tag-only"] = out["reason"]
    for name, data in (("eof", encode(start)+b"\n"), ("truncated", encode(start)[:-1]),
                       ("duplicate-key", b'{"model":"open",'+encode(start)[1:]),
                       ("unknown-model", encode(dict(start, model="certain"))),
                       ("seed-injection", encode(dict(start, seed=42)))):
        out = cli(data)[-1]
        assert out["decision"] == "unknown" and out["reason"] == "invalid"
        issues[name] = out["reason"]
    assert not list(room.iterdir())
    return dict(refused=len(issues), clean_rechecks=recovered, reasons=issues)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    log = json.loads(Path(sys.argv[1]).read_bytes())["D1.05"]["lookup"]
    dest = Path(sys.argv[2])
    with tempfile.TemporaryDirectory() as room:
        output = exercise(Path(room), log)
    for name, data in zip(("example.jsonl", "responses.jsonl"), example(log), strict=True):
        (dest / name).write_bytes(data)
    print(json.dumps(output, indent=2))
