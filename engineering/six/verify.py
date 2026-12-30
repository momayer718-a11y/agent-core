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


def verify():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument(
        "--full",
        action="store_true",
        help="rebuild studies, cohort checks, replay and product tests",
    )
    args.add_argument(
        "--areas",
        action="store_true",
        help="run the eight area verifiers in separate directories",
    )
    options = args.parse_args()
    if not __debug__ or not (ROOT / "corework/contrastscope.py").is_file():
        raise SystemExit("Use the corresponding main checkout with assertions enabled")
    if options.full or options.areas:
        run(["check.py"])
    assert run(["-m", "corework", "--version"], ROOT).strip() == b"core 0.6.1"

    def cli(*args):
        return json.loads(run(["-m", "corework", *args, "--json"], ROOT))

    basic = cli("contrast-demo")
    hidden = cli("contrast-demo", "--unheard")
    assert basic["earlier"]["sides"]["A"]["relation"] == "unknown"
    assert basic["later"]["sides"]["A"]["relation"] == "together"
    assert hidden["later"]["sides"]["A"]["relation"] == "action_only"
    assert hidden["later"]["sides"]["A"]["fixed_rule"]["local"]["minimum"] == 1
    review = cli("scope-demo")
    assert review["state"] == "matched" and review["summary"]["all"]["change"] == 1
    assert (
        review["summary"]["others"]["harmed"] == ["C"]
        and not review["execution_authorized"]
    )
    for script in ("relief", "processes", "bridges"):
        run([script + ".py", "--check"])
    studies = ("earlier", "absence", "warm", "load", "fixture")
    for script in studies:
        run([script + ".py", "dev", "--check"])
    run(["verify.py"], HERE / "silence")
    print(
        "Short checks passed. Both demos, receipt replay, five development sets and the separate timing question.",
        flush=True,
    )
    if options.full:
        run(["-m", "unittest", "discover", "-s", "tests", "-t", ".", "-q"], ROOT)
        run(["-m", "unittest", "test_agent_core", "-q"], ROOT)
        run(["bridges.py", "--full", "--check"])
        run(["cohort.py", "--check"])
        for script in studies:
            run([script + ".py", "hold", "--check"])
            run([script + "_check.py", script + "_dev.json", script + "_hold.json"])
        print(
            "Full verification passed. Five studies, independent reconstructions and matched coverage checks.",
            flush=True,
        )
    if options.areas:
        replay_areas()
        print("All eight isolated studies passed.", flush=True)


if __name__ == "__main__":
    verify()
