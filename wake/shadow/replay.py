"""Run a fresh offline trial into a new folder. No access to an engine."""
import json
from pathlib import Path
import subprocess as sp
import sys

base = Path(__file__).resolve().parent
python = [sys.executable, "-B"]
cases = json.loads((base / "cases.json").read_text())


def snapshot(d):
    return {f.name: (f.stat().st_mtime_ns, f.read_bytes()) for f in d.iterdir()}


def trial(root, name, flags):
    d = root / name
    d.mkdir()
    def publish(gen):
        sp.run(python + [base / "service.py", d, str(gen), *flags], check=True)
    publish(1)
    cmd = python + [base / "check.py", d, "100", "--barrier"]
    def audit():
        before = snapshot(d)
        with sp.Popen(cmd, stdin=sp.PIPE, stdout=sp.PIPE, text=True) as p:
            line = p.stdout.readline()
            if line == "unknown:read\n":
                assert p.wait() == 0 and before == snapshot(d)
                return line.strip()
            assert line == "read\n"
            assert before == snapshot(d)
            if "interrupt" in flags:
                p.terminate()
                out = p.communicate()[0]
                assert p.returncode < 0 and not out
                verdict = "unknown:interrupted"
            else:
                if any(f.startswith("then") for f in flags):
                    publish(2)
                    before = snapshot(d)
                verdict = p.communicate("continue\n")[0].strip()
                assert p.returncode == 0 and verdict
            assert before == snapshot(d)
            return verdict
    first = audit()
    if any(f.startswith("then") for f in flags):
        publish(1)
    repeat = audit()
    result = dict(case=name, action=" ".join(flags) or "normal", advice=first, repeat=repeat)
    (root / (name + ".json")).write_text(json.dumps(result))
    return result


def score(rows):
    truth = json.loads((base / "truth.json").read_text())
    counts = {}
    for method in ("trust", "pause", "cross"):
        c = dict(use_good=0, use_bad=0, stop_bad=0, stop_good=0, insufficient=0, flips=0)
        for r in rows:
            yes = method == "trust" or method == "cross" and r["advice"] == "use"
            good = truth[r["case"]] == "一次有效"
            c[("use" if yes else "stop") + ("_good" if good else "_bad")] += 1
            if method == "cross":
                c["insufficient"] += r["advice"].startswith("unknown:")
                c["flips"] += (r["advice"] == "use") != (r["repeat"] == "use")
        counts[method] = c
    return counts


def run(group, root):
    root.mkdir()
    missing = root / "missing"
    assert sp.check_output(python + [base / "check.py", missing, "100"], text=True).strip() == "unknown:read"
    assert not missing.exists()
    rows = [trial(root, n, s.split()) for n, s in cases.items() if n[0] == group]
    assert rows
    return dict(group=group, n=len(rows), counts=score(rows), rows=rows)


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1], Path(sys.argv[2]).resolve()), indent=2))
