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
    "07": ("lab07", "localcue"),
    "08": ("lab08", "habitspan"),
    "09": ("lab09", "casepool"),
    "10": ("lab10", "casebill"),
    "11": ("lab11", "casebrief"),
    "E1": ("application", "peermatch"),
    "E2": ("shadow", "splitsets"),
    "E3": ("transfer", "maskvote"),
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
    initial = manifest["initial_product"]
    validate_id(initial)
    zones = manifest["lines"]
    ensure(zones.keys() == MODULES.keys(), "work areas")
    baseline = json.loads((HERE / "../six/inventory.json").read_text(encoding="utf-8"))
    prior_product = baseline["product"]
    baseline = baseline["lines"]
    commits = files = 0
    for zone, (folder, module) in MODULES.items():
        line = zones[zone]
        area = f"wake/{folder}/engineering/seven"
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
    ensure((commits, files) == (86, 705), "scope totals")
    left = manifest["previous"]["main"]
    right = manifest["previous"]["research"]
    main_base = left
    study_base = right
    registered = set()
    releases = []
    for tip, paired, names in manifest["verified_history"]:
        ensure(paths("rev-parse", tip + "^") == [left], "main order")
        left = tip
        if paired is None:
            ensure(
                paths("diff", "--name-only", tip + "^", tip) == names,
                "engineering files",
            )
            ensure(
                all(not f.startswith("engineering/") for f in names), "separate product"
            )
            releases.append(tip)
            continue
        ensure(paths("rev-parse", paired + "^") == [right], "study order")
        right = paired
        folder = ":engineering/seven"
        for current in [tip, paired]:
            ensure(
                paths("diff", "--name-only", current + "^", current)
                == ["engineering/seven/" + n for n in names],
                "published scope",
            )
        ensure(
            git("rev-parse", tip + folder) == git("rev-parse", paired + folder),
            "same frozen materials",
        )
        for name in names:
            ensure(name not in registered, "one immutable registration per file")
            registered.add(name)
            key = folder + "/" + name
            ensure(
                git("show", tip + key)
                == git("show", "HEAD" + key)
                == (HERE / name).read_bytes(),
                "unchanged plans, scripts and results",
            )
    ensure(releases == [initial, product] and left == product, "both product versions")
    is_main = bool(paths("ls-tree", "--name-only", "HEAD", "PRECEDENT.md"))
    base = main_base if is_main else study_base
    pin = left if is_main else right
    ensure(git("merge-base", pin, "HEAD").decode().strip() == pin, "published snapshot")
    for name in [
        "agent_core.py",
        "corework",
        "tests",
        "pyproject.toml",
        "PRECEDENT.md",
        "CONTRAST.md",
        "WORKSPACE.md",
        "BALANCE.md",
    ]:
        ensure(
            git("ls-tree", pin, "--", name) == git("ls-tree", "HEAD", "--", name),
            "engineering scope",
        )
    for name in (
        "engineering/one",
        "engineering/two",
        "engineering/three",
        "engineering/four",
        "engineering/five",
        "engineering/six",
        "fieldnotes",
        "prairie",
        "wake",
    ):
        ensure(
            git("ls-tree", base, "--", name) == git("ls-tree", "HEAD", "--", name),
            "earlier material",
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
