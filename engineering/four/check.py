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
    "07": ("lab07", "support"),
    "08": ("lab08", "travel"),
    "09": ("lab09", "chronicle"),
    "10": ("lab10", "unseen"),
    "11": ("lab11", "sourceview"),
    "E1": ("application", "narrowing"),
    "E2": ("shadow", "pairproof"),
    "E3": ("transfer", "commonline"),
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
    baseline = json.loads(
        (HERE / "../three/inventory.json").read_text(encoding="utf-8")
    )
    prior_product = baseline["product"]
    baseline = baseline["lines"]
    commits = files = 0
    for zone, (folder, module) in MODULES.items():
        line = zones[zone]
        area = f"wake/{folder}/engineering/four"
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
    ensure((commits, files) == (68, 483), "scope totals")
    fixed = {
        "16ca6fc203ba16fa931195b8b8e33dcb36520788": ["PLAN.md"],
        "f29761312c1d80a52bf9ea25974f8fbeb81b0254": ["STUDY.md"],
        "06db46d0df17253f01aa063ffec5167114b926f0": ["RECEIVER.md"],
        "57631b72b16f216295b36a7d3467839583e45b13": [
            "study.py",
            "worlds.py",
            "dev.json",
            "LOCK.md",
        ],
        "cac4b695f9a7bcc56ab05bb17043555a6d40b1c8": [
            "control.py",
            "counts.json",
            "intake.py",
            "intake.json",
        ],
        "f3f8c481432deff09ddd032641d5f962290d85c9": ["CONTROL.md"],
        "d190a6ff833976821830cb606785dc0f5ab12255": ["NOTES.md", "transfer.py"],
        "9ca131ea79872bec93f1738ccf5ec9212f85ce63": ["transfer.json", "PILOT.md"],
        "2cc255130ccec533a783efa478fa45937601a9f4": ["MATRIX.md"],
        "7ddef6a2a1d4a95ed2bca11d2b28dc6250628196": [
            "SPARE.md",
            "probe.py",
            "review.py",
        ],
        "61bff55ae9d163112b6676e5e496dad759e60754": ["matrix.json", "EXIT.md"],
    }
    for frozen, names in fixed.items():
        ensure(
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(HERE.parents[1]),
                    "merge-base",
                    "--is-ancestor",
                    frozen,
                    product,
                ],
                check=False,
            ).returncode
            == 0,
            "study order",
        )
        for name in names:
            key = ":engineering/four/" + name
            recorded = git("show", frozen + key)
            ensure(
                recorded == git("show", product + key) == git("show", "HEAD" + key),
                "registered protocol and results",
            )
    root_at = "HEAD" if paths("ls-tree", "--name-only", "HEAD", "TRACE.md") else product
    for path in (
        "corework",
        "tests",
        "pyproject.toml",
        "agent_core.py",
        "TRACE.md",
        "WORKSPACE.md",
        "WARNING.md",
    ):
        ensure(
            git("rev-parse", product + ":" + path)
            == git("rev-parse", root_at + ":" + path),
            "release content",
        )
    base = (
        "c001294304e2e3f3b4685a2593e929493346c85b"
        if root_at == "HEAD"
        else "75bedd5fae1aca5c7a0adf8d156700d2a91c00d1"
    )
    for path in (
        "engineering/one",
        "engineering/two",
        "engineering/three",
        "fieldnotes",
        "prairie",
        "wake",
    ):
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
