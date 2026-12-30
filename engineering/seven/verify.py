"""Run from a main checkout. Standard library only, no downloads or checkouts."""

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
from concurrent.futures import ThreadPoolExecutor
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
        timeout=8000,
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
    def one(pair):
        zone, line = pair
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

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(one, read("inventory.json")["lines"].items()))


STUDIES = ("columns", "both", "limit", "pressure", "occupied")


def exact(study, stage):
    # Compare the published wire format. The original in-memory pairs are
    # tuples, while the corresponding persisted JSON values are lists.
    data = run([study + ".py", stage])
    expected = (HERE / f"{study}_{stage}.json").read_bytes()
    if data != expected:
        raise SystemExit("changed replay bytes for " + study + " " + stage)


def independent(study):
    run([study + "_check.py", study + "_dev.json", study + "_hold.json"])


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
    args.add_argument(
        "--study", choices=STUDIES, help="check both sets of one study on either branch"
    )
    options = args.parse_args()
    if not __debug__:
        raise SystemExit("checks required")
    if options.study:
        if options.full or options.areas:
            args.error("choose one study or one of the full runs")
        for phase in ("dev", "hold"):
            exact(options.study, phase)
        independent(options.study)
        print("Source results and independent check agree.", flush=True)
        return
    if not (ROOT / "corework/localscope.py").is_file():
        raise SystemExit("Use the corresponding main checkout with assertions enabled")
    if options.full or options.areas:
        run(["check.py"])
    assert run(["-m", "corework", "--version"], ROOT).strip() == b"core 0.7.1"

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
    v = cli("precedent-demo")
    a = v["first"]["rows"][0]
    b = v["late"]["rows"][0]
    assert a["prior"]["state"] == "ambiguous" and a["single"] is None
    assert b["prior"]["state"] == "consistent" and b["single"] is True
    assert b["at_decision"] == a["at_decision"] and b["outcome"]["slower"] == ["c"]
    assert not v["late"]["execution_authorized"]
    run(["walk.py"])
    for script in ("relief", "processes", "bridges", "local_check", "nearby"):
        run([script + ".py", "--check"])
    run(["prefix_check.py"])
    studies = STUDIES
    for script in studies:
        exact(script, "dev")
    run(["verify.py"], HERE / "anonymous")
    print(
        "Short checks passed. Precedent reader, old comparisons, handoff, forced inputs, independent study and all development sets.",
        flush=True,
    )
    if options.full:
        run(["-m", "unittest", "discover", "-s", "tests", "-t", ".", "-q"], ROOT)
        run(["-m", "unittest", "test_agent_core", "-q"], ROOT)
        for script in studies:
            exact(script, "hold")
            independent(script)
        for name in ("local_check", "nearby", "bridges"):
            run([name + ".py", "--full", "--check"])
        run(["prefix_check.py", "--full"])
        print(
            "Full verification passed. Five studies, independent replay, target evidence and matched raw comparisons.",
            flush=True,
        )
    if options.areas:
        replay_areas()
        print("All eight isolated studies passed.", flush=True)


if __name__ == "__main__":
    verify()
