"""Run from a main checkout. Standard library only, no downloads or checkouts."""

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def run(args, folder=HERE, *, alone=False):
    env = dict(
        os.environ,
        PYTHONPATH=str(ROOT),
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    env.pop("PYTHONOPTIMIZE", None)
    if alone:
        env = dict(
            PATH=os.defpath,
            HOME=str(folder.parent),
            TMPDIR=str(folder.parent),
            PYTHONUTF8="1",
            PYTHONDONTWRITEBYTECODE="1",
        )
    label = " ".join([folder.name, *args])
    print("Checking", label, flush=True)
    answer = subprocess.run(
        [sys.executable, "-B", *args],
        cwd=folder,
        env=env,
        capture_output=True,
        timeout=3600,
        check=False,
    )
    if answer.returncode:
        sys.stderr.buffer.write(answer.stdout)
        sys.stderr.buffer.write(answer.stderr)
        raise SystemExit("failed " + label)
    return answer.stdout


def read(file):
    return json.loads((HERE / file).read_bytes())


def collect(folder):
    return {
        p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in folder.rglob("*")
        if p.is_file() and not p.is_symlink()
    }


def replay_areas():
    # Run only the eight public, audited studies in a trusted local clone.
    # Each gets a fresh directory and no path to the product package.
    for zone, line in read("inventory.json")["lines"].items():
        tree = line["head"] + ":" + line["folder"]
        archive = subprocess.check_output(
            ["git", "-C", str(ROOT), "archive", "--format=tar", tree]
        )
        with TemporaryDirectory() as tmp:
            base = Path(tmp) / zone
            base.mkdir()
            with tarfile.open(fileobj=io.BytesIO(archive)) as source:
                for item in source:
                    if item.isdir():
                        continue
                    relative = Path(item.name)
                    assert item.isfile() and item.name in line["files"]
                    assert not relative.is_absolute() and ".." not in relative.parts
                    target = base / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open("xb") as output:
                        output.write(source.extractfile(item).read())
            assert collect(base) == line["files"]
            run(["verify.py"], base, alone=True)
            assert collect(base) == line["files"]
            print(
                zone,
                len(line["files"]),
                "files, replayed in a fresh directory",
                flush=True,
            )


def smoke_test():
    # Smoke-test the public CLI and exact reordering without requiring any area Git objects.
    import copy

    demo = json.loads(run(["examples.py", "--case", "free"]))
    sample = {"required": ["reset"]}
    for arm in ("base", "trial"):
        source = {k: demo[k] for k in ("jobs", "ready", "capacity")}
        source["conditions"] = {"reset": {job: [3, 0] for job in source["jobs"]}}
        source["events"] = [e for e in demo["events"] if e["arm"] == arm]
        sample[arm] = source
    with TemporaryDirectory() as scratch:
        path = Path(scratch) / "cases.json"

        def audit(entry, *extra):
            path.write_text(json.dumps(entry))
            return json.loads(
                run(
                    ["-m", "corework", "pair-balance", str(path), "--before", "60", *extra],
                    ROOT,
                )
            )

        assert audit(sample)["view"]["verdict"]["clean_joint"]
        item = copy.deepcopy(sample)
        for k in ("base", "trial"):
            item[k]["jobs"]["a1"][-1] = 9
        assert audit(dict(sample, base=item["base"]))["pairing"] == "different"
        batch = {
            "required": sample["required"],
            "base": [sample["base"], item["base"]],
            "trial": [item["trial"], sample["trial"]],
        }
        assert audit(batch, "--batch")["summary"]["unique"] == 2
        sample["base"]["conditions"] = {}
        assert audit(sample)["pairing"] == "unknown"


def verify():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument(
        "--full",
        action="store_true",
        help="rerun central studies, comparisons and product tests",
    )
    args.add_argument(
        "--areas",
        action="store_true",
        help="also run the pinned studies of all eight independent areas",
    )
    opt = args.parse_args()
    if not __debug__ or not (ROOT / "corework/balance.py").is_file():
        raise SystemExit("Use a main checkout with assertions enabled")
    if opt.full or opt.areas:
        run(["check.py"])
    assert run(["-m", "corework", "--version"], ROOT).strip() == b"core 0.5.1"
    demo = json.loads(run(["-m", "corework", "balance-demo", "--json"], ROOT))
    assert [k["state"] for k in demo["cuts"]] == ["incomplete", "complete"]
    assert demo["early"]["verdict"] is None
    assert demo["late"]["verdict"]["joint"] and not demo["late"]["verdict"]["clean_joint"]
    assert demo["late"]["verdict"]["net"] == 8
    assert {k: v for k, v in demo["late"]["delta"]["delta"].items() if v > 0} == dict(
        q3=1, q5=1
    )
    assert json.loads(run(["intake.py"])) == read("intake.json")
    cases = json.loads(run(["examples.py", "--json"]))
    assert cases["free"]["verdict"]["clean_joint"]
    assert cases["busy"]["verdict"]["harmed"] == ["a", "b"]
    for name, extra in (("bridge", 2), ("day", 40)):
        view = cases[name]
        old, new = [view["arms"][arm]["by_side"] for arm in ("base", "trial")]
        assert sum(new[s]["late"] - old[s]["late"] for s in "ab") == extra
        assert not view["verdict"]["joint"] and view["verdict"]["net"] > 0
    smoke_test()
    checks = (
        ("primary", "primary", "independent"),
        ("streak", "streak", "paired"),
        ("forks", "forks", "refork"),
        ("consequence", "cost", "retrace"),
        ("warmth", "warmth", "heatcheck"),
    )
    for program, base, other in checks:
        assert json.loads(run([program + ".py", "dev"])) == read(base + "_dev.json")
    print(
        "Short checks passed. All five development sets, the handoff and four contrasts.",
        flush=True,
    )
    if opt.full:
        run(["-m", "unittest", "discover", "-s", "tests", "-t", ".", "-q"], ROOT)
        run(["-m", "unittest", "test_agent_core", "-q"], ROOT)
        run(["pilot.py", "--check"])
        run(["match.py", "--grid"])
        run(["verify.py"], HERE / "plain")
        for program, base, other in checks:
            run([program + ".py", "hold", "--check"])
            run([other + ".py", base + "_dev.json", base + "_hold.json"])
        print(
            "Full verification passed. Five studies, independent reconstructions, two workers and the boundary proof examples.",
            flush=True,
        )
    if opt.areas:
        replay_areas()
        print("All eight isolated studies passed.", flush=True)


if __name__ == "__main__":
    verify()
