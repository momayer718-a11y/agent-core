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
        timeout=2400,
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
    if not __debug__ or not (ROOT / "corework/exitlag.py").is_file():
        raise SystemExit("Use a main checkout with assertions enabled")
    if opt.full or opt.areas:
        run(["check.py"])
    assert run(["-m", "corework", "--version"], ROOT).strip() == b"core 0.4.2"
    demo = json.loads(run(["-m", "corework", "trace-demo", "--json"], ROOT))
    assert [v["state"] for v in demo["cuts"]] == ["incomplete", "unique", "conflict"]
    assert demo["timeline"]["candidate_history"]["lost"] == 9
    assert json.loads(run(["intake.py"])) == read("intake.json")
    assert "出口等待 2 拍" in run(["scope.py", "--demo"]).decode()
    run(["pilot.py", "--check"])
    assert json.loads(run(["study.py", "dev"])) == read("dev.json")
    assert (
        json.loads(run(["transfer.py", "dev"])) == read("transfer.json")["development"]
    )
    assert json.loads(run(["probe.py", "dev"])) == read("matrix.json")["development"]
    print("Short checks passed. Synthetic work only.", flush=True)
    if opt.full:
        run(["-m", "unittest", "discover", "-s", "tests", "-t", ".", "-q"], ROOT)
        run(["-m", "unittest", "test_agent_core", "-q"], ROOT)
        for job in (
            ["study.py", "check"],
            ["control.py"],
            ["transfer.py", "check"],
            ["probe.py", "check"],
            ["review.py"],
            ["scope.py", "--check"],
        ):
            run(job)
        for name in ("boundary", "stagger"):
            run(["verify.py"], HERE / name)
        print(
            "Full verification passed. Live pipe replay used the archived orders.",
            flush=True,
        )
    if opt.areas:
        replay_areas()
        print("All eight isolated studies passed.", flush=True)


if __name__ == "__main__":
    verify()
