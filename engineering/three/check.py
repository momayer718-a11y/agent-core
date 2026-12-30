"""Audit published Git objects with no branch-code execution or network access."""

import hashlib
import io
import json
import re
import subprocess
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODULES = {
    "07": ("lab07", "exposure"),
    "08": ("lab08", "envelope"),
    "09": ("lab09", "asof"),
    "10": ("lab10", "cadence"),
    "11": ("lab11", "notices"),
    "E1": ("application", "decisionlog"),
    "E2": ("shadow", "firstloss"),
    "E3": ("transfer", "lookahead"),
}


def ensure(ok, label):
    if not ok:
        raise ValueError(f"verification failed for {label}")


def git(*args):
    return subprocess.check_output(["git", "-C", str(HERE.parents[1]), *args])


def paths(*args):
    return git(*args).decode().splitlines()


def validate_id(commit):
    ensure(
        isinstance(commit, str) and re.fullmatch("[0-9a-f]{40}", commit), "commit ID"
    )


def check():
    manifest = json.loads((HERE / "inventory.json").read_text(encoding="utf-8"))
    product = manifest["product"]
    validate_id(product)
    zones = manifest["lines"]
    ensure(zones.keys() == MODULES.keys(), "work areas")
    baseline = json.loads((HERE / "../two/inventory.json").read_text(encoding="utf-8"))
    prior_product = baseline["product"]
    baseline = baseline["lines"]
    commits = files = 0
    for zone, (folder, module) in MODULES.items():
        line = zones[zone]
        area = f"wake/{folder}/engineering/three"
        ensure(line["folder"] == area and line["module"] == module, zone)
        ensure(line["base"] == baseline[zone]["head"], "phase boundary")
        ensure(line["branch"] == baseline[zone]["branch"], "branch identity")
        begin = line["base"]
        head = line["head"]
        validate_id(begin)
        validate_id(head)
        revisions = paths("rev-list", "--reverse", begin + ".." + head)
        ensure(
            revisions and revisions == line["commits"] and revisions[-1] == head,
            "commits",
        )
        records = paths(
            "log",
            "--reverse",
            "--pretty=format:%H %P",
            "--name-only",
            begin + ".." + head,
        )
        parent = begin
        batches = {}
        for text in records:
            if not text:
                continue
            if re.fullmatch(r"[0-9a-f]{40} [0-9a-f]{40}", text):
                h, prev = text.split()
                ensure(prev == parent, "single-parent history")
                batches[h] = []
                parent = h
            else:
                ensure(text.startswith(area + "/"), "file outside study")
                batches[parent].append(text)
        ensure(list(batches) == revisions and all(batches.values()), "complete history")
        ensure(batches[revisions[0]] == [area + "/PLAN.md"], "first registration")
        tree = head + ":" + area
        listed = paths("ls-tree", "-r", tree)
        ensure(all(row.startswith("100644 blob ") for row in listed), "regular files")
        expected = line["files"]
        ensure(
            {row.split("\t", 1)[1] for row in listed} == expected.keys(), "entire tree"
        )
        ensure(
            {"REPORT.md", "verify.py", module + ".py", "test_" + module + ".py"}
            <= expected.keys(),
            zone,
        )
        actual = {}
        raw = git("archive", "--format=tar", tree)
        with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
            for entry in archive:
                if entry.isdir():
                    continue
                ensure(entry.isfile() and entry.name not in actual, "archive member")
                payload = archive.extractfile(entry).read()
                actual[entry.name] = hashlib.sha256(payload).hexdigest()
        ensure(actual == expected, "all file contents")
        name = module + ".py"
        integrated = git("show", product + ":corework/" + name)
        ensure(
            hashlib.sha256(integrated).hexdigest() == actual[name], "integrated module"
        )
        original_test = git("show", tree + "/test_" + module + ".py").decode("utf-8")
        adjusted = re.sub(
            "(?m)^( *)from " + module + r" import ",
            r"\1from corework." + module + " import ",
            original_test,
        )
        adjusted = re.sub(
            "(?m)^( *)import " + module + r"(?=\s|$)",
            r"\1from corework import " + module,
            adjusted,
        )
        ensure(
            adjusted.encode("utf-8")
            == git("show", product + ":tests/test_" + module + ".py"),
            "only imports adjusted",
        )
        prev_file = ":corework/" + baseline[zone]["module"] + ".py"
        ensure(
            git("show", prior_product + prev_file) == git("show", product + prev_file),
            "previous standalone module",
        )
        print(
            f"{zone} {head[:12]} {len(revisions)} commits, {len(actual)} files, {name} identical"
        )
        commits += len(revisions)
        files += len(actual)
    ensure((commits, files) == (69, 375), "scope totals")
    fixed = {
        "f40418510500d67f0d1fdaf958d2a9b41e322b68": (
            "corework/learner.py",
            "corework/guard.py",
            "engineering/three/MATRIX.md",
            "engineering/three/study.py",
            "engineering/three/worlds.py",
            "engineering/three/dev.json",
            "engineering/three/HOLDOUT.md",
        ),
        "83dac64ff628c071a48b935187dc5ff33fdac44a": (
            "corework/returning.py",
            "engineering/three/CONTROL.md",
            "engineering/three/counts.json",
            "engineering/three/NOTES.md",
            "engineering/three/RECEIVER.md",
            "engineering/three/transfer.py",
        ),
    }
    for frozen, names in fixed.items():
        for name in names:
            ensure(
                git("show", frozen + ":" + name) == git("show", product + ":" + name),
                "frozen reader and validation design",
            )
    root_at = product
    if paths("ls-tree", "--name-only", "HEAD", "WARNING.md"):
        root_at = "HEAD"
    for path in (
        "corework",
        "tests",
        "pyproject.toml",
        "agent_core.py",
        "WARNING.md",
        "WORKSPACE.md",
    ):
        ensure(
            git("rev-parse", product + ":" + path)
            == git("rev-parse", root_at + ":" + path),
            "release content",
        )
    base = (
        "fae9745454c0f8125fb1e9f8549e15f9b80b18f4"
        if root_at == "HEAD"
        else "4775c04cc1d4bbc05d810840cac0d930b4577df8"
    )
    for path in ("engineering/one", "engineering/two", "fieldnotes", "prairie", "wake"):
        ensure(
            git("ls-tree", base, "--", path) == git("ls-tree", "HEAD", "--", path),
            "previous studies",
        )
    original = "6becc9563734ec289b3ccaac77cd509162c2821b"
    ensure(
        git("show", original + ":agent_core.py")
        == git("show", product + ":agent_core.py"),
        "legacy Store unchanged",
    )
    print(f"8 areas, {commits} commits, {files} files. Legacy ledger unchanged.")


if __name__ == "__main__":
    check()
