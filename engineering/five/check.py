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
    "07": ("lab07", "slots"),
    "08": ("lab08", "localpast"),
    "09": ("lab09", "twostream"),
    "10": ("lab10", "jobtime"),
    "11": ("lab11", "pairview"),
    "E1": ("application", "unfinished"),
    "E2": ("shadow", "itemdiff"),
    "E3": ("transfer", "bothgain"),
}


def ensure(ok, label):
    if not ok:
        raise ValueError(f"verification failed for {label}")


def git(*args):
    return subprocess.check_output(["git", "-C", str(HERE.parents[1]), *args])


def paths(*args):
    return git(*args).decode().splitlines()


def validate_id(commit):
    ensure(isinstance(commit, str) and re.fullmatch("[0-9a-f]{40}", commit), "commit ID")


def check():
    manifest = json.loads((HERE / "inventory.json").read_text(encoding="utf-8"))
    product = manifest["product"]
    validate_id(product)
    initial = manifest["initial_product"]
    validate_id(initial)
    zones = manifest["lines"]
    ensure(zones.keys() == MODULES.keys(), "work areas")
    baseline = json.loads((HERE / "../four/inventory.json").read_text(encoding="utf-8"))
    prior_product = baseline["product"]
    baseline = baseline["lines"]
    commits = files = 0
    for zone, (folder, module) in MODULES.items():
        line = zones[zone]
        area = f"wake/{folder}/engineering/five"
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
        ensure({row.split("\t", 1)[1] for row in listed} == expected.keys(), "entire tree")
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
        ensure(hashlib.sha256(integrated).hexdigest() == actual[name], "integrated module")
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
            adjusted.encode("utf-8") == git("show", product + ":tests/test_" + module + ".py"),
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
    ensure((commits, files) == (74, 500), "scope totals")
    fixed = [
        [
            "fb565a9ae0a766161d766445f8c5658db2d73699",
            "502f96fbcc140fc16ed7109ce1eec931092bf94a",
            ["PLAN.md"],
        ],
        [
            "26ab380fb9928bcdbf9b923b893502d8456ef522",
            "baaf62a52d0d920a633abc088e434c3571b02e64",
            ["STUDY.md"],
        ],
        [
            "2677778fc02cc1afd43795205bdf93c4d1f8f183",
            "6fe193d75acf39c7bbf4797e585e7ae6c21327d4",
            ["LOCK.md", "independent.py", "primary.py", "primary_dev.json"],
        ],
        [
            "106d22e971e598c9d5b3e3bdb37fa5a54bb950a9",
            "dcfa1db6c915ecab1f74af54b5d59ad84cba57b3",
            ["FIRST.md", "primary_hold.json"],
        ],
        [
            "b3185990f4088f4095630d50b2978d558db4aceb",
            "8ba5bd8e4153c194882e08ec8c1ce4b4ff24e4d0",
            ["plain/PLAN.md", "plain/REPORT.md", "plain/queueing.py", "plain/verify.py"],
        ],
        [
            "f9cc2a1c035417743ce2c184b30ed7d8e88126d8",
            "a70c7dc4b76b89111b1198d0f47714b875088fc0",
            ["STREAK.md"],
        ],
        [
            "0642b312248671ede8ba76c2715c791146516dbe",
            "82d19e64861cd2abf40ef4c6d88c6aae1428fb09",
            [
                "PILOT.md",
                "READY.md",
                "RECEIVER.md",
                "paired.py",
                "streak.py",
                "streak_dev.json",
            ],
        ],
        [
            "58490bd479cdba5119f2c9f8ef66fe582b2b2c9f",
            "3a34391f1424666e176c188c2042636219756509",
            ["SECOND.md", "streak_hold.json"],
        ],
        [
            "4547595656f5acff362fde107d53b0cb48c04bce",
            "54ff6712748182a08f01e647f820e250becf396d",
            [
                "FIELD.md",
                "FORK.md",
                "intake.json",
                "intake.py",
                "pilot.json",
                "pilot.py",
                "worker.py",
            ],
        ],
        [
            "c77184578f22e905768de137e866b873cb878f45",
            "1c9e38af02977c272ccbbd1a9d8b5e7d88d1fdbe",
            ["BRANCHES.md", "forks.py", "forks_dev.json", "refork.py"],
        ],
        [
            "d0c86c9d94477f152d53a0b33cefeded798a79af",
            "8f24fd5463dc69dfd7422a22558d58d5ec468746",
            ["RETURN.md", "THIRD.md", "WARMTH.md", "forks_hold.json"],
        ],
        [
            "dc667cb645c1180e74cb2af1e105f638bddbdc34",
            "03fa142ab996685d30c59fe76b4890e934fb0349",
            ["HORIZON.md", "consequence.py", "cost_dev.json", "retrace.py"],
        ],
        [
            "af5b22b39395c09eb0a86eb1cb8b6207c6417ee1",
            "df64f1ce8206d01f9ef6e286a0bb638939e94eab",
            [
                "FOURTH.md",
                "PLATE.md",
                "cost_hold.json",
                "heatcheck.py",
                "warmth.py",
                "warmth_dev.json",
            ],
        ],
        [
            "e05aa22b743254e34584ed4ec60ab3d862e82722",
            "4b8b5be1a0c2fa65f53d07d22eb65e89e284c50c",
            ["FIFTH.md", "warmth_hold.json"],
        ],
    ]
    main_base = "1ad29ed39d1b846ebcc6d9cb80d42f9af811051e"
    other_base = "cc0dcfae516a45854a5602b355843c342cca460c"
    left, right = main_base, other_base
    for index, (public, peer, names) in enumerate(fixed):
        if index == 6:
            ensure(paths("rev-parse", initial + "^") == [left], "release position")
            left = initial
        ensure(
            paths("rev-parse", public + "^") == [left]
            and paths("rev-parse", peer + "^") == [right],
            "publication order",
        )
        for tip in (public, peer):
            ensure(
                paths("diff", "--name-only", tip + "^", tip)
                == ["engineering/five/" + n for n in names],
                "publication scope",
            )
        folder = ":engineering/five"
        ensure(
            git("rev-parse", public + folder) == git("rev-parse", peer + folder),
            "same frozen trees",
        )
        for name in names:
            key = ":engineering/five/" + name
            recorded = git("show", public + key)
            ensure(
                recorded == git("show", "HEAD" + key) == (HERE / name).read_bytes(),
                "registered inputs, code and observations",
            )
        left, right = public, peer
    release_parent = "f711e7bf6c872f45c724f9a61a856553d39062d7"
    other_parent = "8020854586137d7babdced7be66b4cace36921e8"
    ensure(paths("rev-parse", release_parent + "^") == [left], "original integration")
    ensure(paths("rev-parse", other_parent + "^") == [right], "research integration")
    ensure(paths("rev-parse", product + "^") == [release_parent], "patch order")
    ensure(
        git("rev-parse", release_parent + ":engineering/five")
        == git("rev-parse", other_parent + ":engineering/five"),
        "same initial integration",
    )
    original_pins = json.loads(git("show", release_parent + ":engineering/five/inventory.json"))
    ensure(
        original_pins["product"] == initial and original_pins["lines"] == zones,
        "same eight original versions",
    )
    ensure(
        paths("diff", "--name-only", release_parent, product)
        == [
            "BALANCE.md",
            "README.md",
            "WORKSPACE.md",
            "corework/balancecli.py",
            "corework/cli.py",
            "corework/pairing.py",
            "pyproject.toml",
            "tests/test_balancebook.py",
            "tests/test_pairing.py",
        ],
        "exact 0.5.1 patch",
    )
    left, right = product, other_parent
    is_main = bool(paths("ls-tree", "--name-only", "HEAD", "BALANCE.md"))
    base = main_base if is_main else other_base
    tip = left if is_main else right
    ensure(
        subprocess.run(
            ["git", "-C", str(HERE.parents[1]), "merge-base", "--is-ancestor", tip, "HEAD"],
            check=False,
        ).returncode
        == 0,
        "study sequence",
    )
    for path in (
        "corework",
        "tests",
        "pyproject.toml",
        "agent_core.py",
        "BALANCE.md",
        "TRACE.md",
        "WORKSPACE.md",
        "WARNING.md",
    ):
        pin = product if is_main else other_base
        ensure(
            git("ls-tree", pin, "--", path) == git("ls-tree", "HEAD", "--", path),
            "release content and isolation",
        )
    for path in (
        "engineering/one",
        "engineering/two",
        "engineering/three",
        "engineering/four",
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
        git("show", original + ":agent_core.py") == git("show", product + ":agent_core.py"),
        "legacy Store unchanged",
    )
    print(f"8 areas, {commits} commits, {files} files. Legacy ledger unchanged.")


if __name__ == "__main__":
    check()
