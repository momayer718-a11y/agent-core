"""Audit the eight published snapshots in a full clone. Never execute branch code."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
FOLDERS = dict(zip("07 08 09 10 11 E1 E2 E3".split(),
                   "lab07 lab08 lab09 lab10 lab11 application shadow transfer".split(),
                   strict=True))
URL = "https://github.com/momayer718-a11y/agent-core/"


def git(*args):
    return subprocess.check_output(["git", "-C", str(HERE), *args])


def lines(*args):
    return git(*args).decode().splitlines()


def require(condition, *where):
    if not condition:
        raise ValueError("Mismatch: " + " ".join(map(str, where)))


def check():
    manifest = json.loads((HERE / "branches.json").read_text())
    index = (HERE / "INDEX.md").read_text()
    results = (HERE / "RESULTS.md").read_text()
    require(manifest.keys() == FOLDERS.keys(), "branches")
    commits_seen = files_seen = 0
    for key, record in manifest.items():
        path = "wake/" + FOLDERS[key] + "/prairie/fifth"
        require(path == record["dir"], key, "path")
        parent, head = record["base"], record["head"]
        history = record["commits"]
        require(all(re.fullmatch("[0-9a-f]{40}", h) for h in [parent, head, *history]),
                key, "object names")
        require(len(history) >= 3 and history[-1] == head, key, "endpoint")
        require(history == lines("rev-list", "--reverse", parent + ".." + head), key, "history")
        require(not lines("ls-tree", "-r", "--full-tree", parent, "--", path), key, "base")
        for i, change in enumerate(history):
            require(lines("show", "-s", "--format=%P", change) == [parent], key, change, "parent")
            names = lines("diff", "--no-renames", "--name-only", parent, change)
            require(names and all(name.startswith(path + "/") for name in names), key, change, "scope")
            docs = [n for n in names if n.endswith(".md")]
            if i < 2 or change == head:
                name = ("PLAN.md", "PIVOT.md")[i] if i < 2 else "REPORT.md"
                require(path + "/" + name in docs, key, change, name)
            if change != head:
                if not docs:
                    require(URL + "commit/" + change in index, key, "commit link")
                for name in docs:
                    require(URL + "blob/" + change + "/" + name in index, key, "link", name)
                    require(git("show", change + ":" + name) == git("show", head + ":" + name),
                            key, change, "document changed", name)
            parent = change
        require(URL + "blob/" + head + "/" + path + "/REPORT.md" in results, key, "report link")
        files = lines("ls-tree", "--full-tree", "-r", "--name-only", head + ":" + path)
        require(set(files) == set(record["files"]) and "verify.py" in files, key, "file inventory")
        for name in files:
            data = git("show", head + ":" + path + "/" + name)
            require(hashlib.sha256(data).hexdigest() == record["files"][name], key, name)
        files_seen += len(files)
        commits_seen += len(history)
        print(key, head[:12], len(history), "commits,", len(files), "files")
    require((commits_seen, files_seen) == (41, 149), "totals")
    print(len(manifest), "branches,", commits_seen, "commits,", files_seen, "files verified")


if __name__ == "__main__":
    check()
