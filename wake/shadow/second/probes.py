"""Out-of-denominator refusal tests. All mutations are in memory."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from scenes import Scene, wire
from trial import HERE, checker, dumps, exchange, snapshot


def challenges():
    good, _ = wire(17, Scene(), "bound", 0)
    yield "truncated", dumps(good)[:-1], True, "unknown:invalid"
    yield "duplicate-key", '{"allow":false,' + dumps(good)[1:], True, "unknown:invalid"
    yield "unexpected-label", dumps(good | {"actual": "once"}), True, "unknown:invalid"
    yield "no-authority", '{"allow":false}', False, "unknown:permission"
    yield "lost-authority", dumps(good), False, "unknown:revoked"
    yield "missing-source", dumps(wire(17, Scene(), "removed", 0)[0]), True, "unknown:no-source"
    yield "missing-fence", dumps(good | {"F": None}), True, "unknown:no-fence"
    yield "copy-as-source", dumps(good | {"link": "copy"}), True, "unknown:dependent"
    for field, value, expected in (
            ("last", True, "invalid"), ("last", 1, "range"), ("first", 2, "invalid"),
            ("through", 99, "watermark"), ("digest", "0" * 64, "digest")):
        msg = good | {"F": good["F"] | {field: value}}
        yield "fence-" + field + "-" + expected, dumps(msg), True, "unknown:" + expected
    # Round trip to avoid editing the scope of both the query and its evidence.
    for name, mutate, expected in (
            ("wrong-generation", lambda m: m["B"]["scope"].__setitem__(1, 0), "invalid"),
            ("wrong-cut", lambda m: m["F"]["scope"].__setitem__(2, 101), "invalid"),
            ("wrong-partition", lambda m: m["B"]["scope"].__setitem__(0, "other"), "invalid"),
            ("boolean-result", lambda m: m["B"]["pages"][0][1][0].__setitem__(2, True), "invalid"),
            ("duplicate-page", lambda m: m["B"]["pages"].insert(0, m["B"]["pages"][0]), "invalid"),
            ("duplicate-slot", lambda m: m["B"]["pages"][0][1][1].__setitem__(0, 1), "invalid"),
            ("missing-page", lambda m: m["B"]["pages"].pop(1), "gap"),
            ("missing-slot", lambda m: m["B"]["pages"][0][1].pop(1), "gap"),
            ("no-pages", lambda m: m["B"]["pages"].clear(), "gap"),
            ("changed-value", lambda m: m["B"]["pages"][-1][1][-1].__setitem__(2, 0), "digest")):
        msg = json.loads(dumps(good))
        mutate(msg)
        yield name, dumps(msg), True, "unknown:" + expected


def probe(folder):
    before = snapshot(folder)
    controls = [(wire(17, Scene(action), "bound", 0), expected) for action, expected in
                (("one", "use:once"), ("none", "deny:zero"), ("two", "deny:repeat"),
                 ("wrong", "deny:mismatch"))]
    rejected = {}
    recovered = 0
    with checker(folder) as p:
        for name, line, after, expected in challenges():
            got, handshake = exchange(p, line, after)
            assert got == expected and name not in rejected, (name, expected, got)
            assert handshake == (expected not in ("unknown:invalid", "unknown:permission"))
            rejected[name] = got
            (msg, consent), verdict = controls[recovered % len(controls)]
            assert exchange(p, dumps(msg), consent) == (verdict, True)
            recovered += 1
    # No second authorization message. No reusable result may leave the checker.
    res = subprocess.run([sys.executable, "-I", "-S", "-B", str(HERE / "audit.py")],
                         input=dumps(controls[0][0][0]) + "\n", capture_output=True, text=True,
                         check=True, cwd=folder, env={})
    assert res.stdout.splitlines() == ["read", "unknown:revoked"] and not res.stderr
    rejected["end-before-authorization"] = "unknown:revoked"
    assert before == snapshot(folder)
    return dict(rejections=rejected, refused=len(rejected), clean_controls=recovered)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    with tempfile.TemporaryDirectory() as dest:
        print(json.dumps(probe(Path(dest)), indent=2))
