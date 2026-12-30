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
    "07": ("lab07", "frontier"),
    "08": ("lab08", "renewal"),
    "09": ("lab09", "ranges"),
    "10": ("lab10", "delay"),
    "11": ("lab11", "briefing"),
    "E1": ("application", "blocks"),
    "E2": ("shadow", "effects"),
    "E3": ("transfer", "residue"),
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
    baseline = json.loads((HERE / "../one/inventory.json").read_text(encoding="utf-8"))
    prior_product = baseline["product"]
    baseline = baseline["lines"]
    commits = files = 0
    for zone, (folder, module) in MODULES.items():
        line = zones[zone]
        area = f"wake/{folder}/engineering/two"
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
    ensure((commits, files) == (63, 270), "scope totals")
    frozen = "46addb54432bed99167d2a9f3962fb11f7a221d6"
    for name in (
        "corework/learner.py",
        "engineering/two/study.py",
        "engineering/two/dev.json",
        "engineering/two/HOLDOUT.md",
    ):
        ensure(
            git("show", frozen + ":" + name) == git("show", product + ":" + name),
            "frozen transfer",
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
