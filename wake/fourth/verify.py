"""Verify the fourth round in a trusted checkout. Python 3.14, standard library, offline."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
# Folder, original seats, branch commits, files. The counts do not absorb follow-ups.
STUDIES = {
    "07": ("lab07", 39, 24, 34), "08": ("lab08", 39, 40, 40),
    "09": ("lab09", 39, 29, 23), "10": ("lab10", 52, 52, 62),
    "11": ("lab11", 39, 30, 24), "E1": ("application", 0, 14, 23),
    "E2": ("shadow", 0, 13, 32), "E3": ("transfer", 39, 24, 16),
}
EXTRA = {"rows": ("wake/fourth/rows", 36), "unit": ("wake/lab08/fourth/unit", 18),
         "free": ("wake/lab10/fourth/free", 48), "readout": ("wake/fourth/readout", 24)}
CALLS = {"07": 416, "08": 234, "09": 117, "10": 264, "11": 394, "E3": 209,
         "rows": 201, "unit": 166, "free": 243, "readout": 116}
REJECTIONS = {"10": 1, "11": 1, "E3": 9}
BRANCHES = ("main", "research/agent-worlds")


def require(ok, label):
    if not ok:
        raise ValueError(label)


def unique(pairs):
    d = {}
    for k, v in pairs:
        require(k not in d, f"Duplicate key {k}")
        d[k] = v
    return d


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_id(kind, data):
    # Match the Git object IDs in the published snapshots without a .git directory.
    return hashlib.sha1(f"{kind} {len(data)}".encode() + bytes(1) + data, usedforsecurity=False).digest()


def git_tree(folder, names):
    items = {}
    for name in names:
        parts = name.split("/")
        table = items
        for part in parts[:-1]:
            table = table.setdefault(part, {})
        table[parts[-1]] = git_id("blob", (folder / name).read_bytes())

    def pack(table):
        raw = bytearray()
        for name in sorted(table, key=lambda n: (n + ("/" if isinstance(table[n], dict) else "")).encode()):
            value = table[name]
            mode, oid = ("40000", pack(value)) if isinstance(value, dict) else ("100644", value)
            raw.extend((mode + " " + name).encode() + bytes(1) + oid)
        return git_id("tree", raw)

    return pack(items).hex()


def scan(folder, section, expected):
    require(folder.is_dir() and not folder.is_symlink() and not folder.parent.is_symlink(),
            f"Missing or linked directory {section}")
    found = set()
    for f in folder.rglob("*"):
        require(not f.is_symlink(), f"Link in {section}")
        if f.is_dir():
            continue
        rel = f.relative_to(folder)
        if f.name == ".DS_Store" or ("__pycache__" in rel.parts and f.suffix == ".pyc"):
            continue
        require(f.is_file(), f"Unexpected entry in {section}")
        if f != HERE / "files.json":
            found.add(rel.as_posix())
    require(found == set(expected), f"File list differs: {section} {sorted(found ^ set(expected))[:4]}")
    for name in sorted(found):
        require(sha(folder / name) == expected[name], f"Changed: {section}/{name}")
    return len(found)


def inventory():
    for path in (HERE / "files.json", HERE / "summary.json"):
        require(path.is_file() and not path.is_symlink(), "Missing manifest or summary")
    manifest = read(HERE / "files.json")
    require(set(manifest) == set(STUDIES) | {"00"}, "Manifest sections")
    n = scan(HERE, "00", manifest["00"]) + 1
    meta = read(HERE / "summary.json")
    require(meta["edition"] in BRANCHES and meta["status"] == "complete", "Edition/status")
    main = meta["edition"] == "main"
    included = [k for k in STUDIES if k.isdigit() or main]
    require(included == meta["included"], "Included studies")
    for name in ("ENGINEERING.md", "engineering.py", "engineering.json", "paper.py", "paper.json"):
        require((HERE / name).is_file() == main, "Engineering scope")
    for k, (name, _, _, size) in STUDIES.items():
        folder = ROOT / "wake" / name / "fourth"
        entries = manifest[k]
        require(len(entries) == size and all(re.fullmatch("[0-9a-f]{64}", h) for h in entries.values()),
                f"Manifest counts: {k}")
        if k in included:
            n += scan(folder, k, entries)
            require(git_tree(folder, entries) == meta["studies"][k]["tree"], f"Git tree: {k}")
        else:
            require(not folder.exists() and not folder.is_symlink(), "Engineering directory in research")
    return meta, manifest, n


def history(meta, manifest):
    reg, log = read(HERE / "registrations.json"), read(HERE / "history.json")
    require(set(reg) == set(meta["studies"]) == set(STUDIES), "Studies")
    require(set(log) == set(STUDIES) | set(BRANCHES), "History coverage")
    require(set(meta["followups"]) == set(EXTRA), "Follow-ups")
    seen, by_branch = set(), {}
    for key, item in log.items():
        commits = [h for h, title in item["commits"] if title.strip()]
        require(len(commits) == len(item["commits"]) == len(set(commits)) and not seen.intersection(commits),
                "Repeated or untitled commit")
        seen.update(commits)
        require(all(re.fullmatch("[0-9a-f]{40}", h) for h in [item["base"], *commits])
                and commits[-1] == item["tip"], "History endpoints")
        by_branch[item["branch"]] = commits
        if key in BRANCHES:
            require(key == item["branch"] and len(commits) == (65 if key == "main" else 62), "Index cutoff")
            continue
        d, n, count, files = STUDIES[key]
        r, z = reg[key], meta["studies"][key]
        require(r["base"] == item["base"] and r["branch"] == item["branch"] == z["branch"]
                and r["dir"] == z["folder"] == f"wake/{d}/fourth"
                and r["n"] == n and z["lineages"] == r["lineages"] == n // 13
                and r["plan"] == z["registration"] == commits[0] and item["tip"] == z["tip"]
                and len(commits) == count and z["commits"] == commits and z["file_count"] == files,
                f"Registration/history: {key}")
        if key in meta["included"]:
            plan = (ROOT / r["dir"] / "PLAN.md").read_bytes()
            require(git_id("blob", plan).hex() == r["plan_blob"], f"Original plan: {key}")
    for k, (directory, n) in EXTRA.items():
        z = meta["followups"][k]
        require(z["folder"] == directory and z["planned"] == n, f"Follow-up: {k}")
        for prefix, b in [("", z["branch"])] + ([("research_", BRANCHES[1])] if k in ("rows", "readout") else []):
            order = by_branch[b]
            require(order.index(z[prefix+"registration"]) < order.index(z[prefix+"report"]), f"Order: {k}")
    m = meta["milestones"]
    for i, b in enumerate(BRANCHES):
        order = by_branch[b]
        keys = ("plans", "first301", "choice_plan", "readout_openings", "readout_actions", "history_cutoff")
        steps = [order.index(m[k+"_main_research"][i]) for k in keys]
        require(steps == sorted(set(steps)) and steps[0] == 0 and steps[-1] == len(order)-1, "Milestones")
        prefix = "research_" if i else ""
        r = meta["followups"]["readout"]
        require(steps[1] < order.index(r[prefix+"registration"]) < steps[2] < steps[3]
                < steps[4] < order.index(r[prefix+"report"]) < steps[5], "Readout order")
    ten = meta["studies"]["10"]["commits"]
    require(ten[27] == m["original_10"][0] and ten[28] == meta["followups"]["free"]["registration"]
            and ten.index(m["free_actions"][0]) > 28 and ten[-1] == m["free_complete"][0], "10 split")
    for subset, label in [(STUDIES, "study"), (meta["included"], "included")]:
        require(sum(len(manifest[k]) for k in subset) == meta[label+"_files"]
                and sum(len(log[k]["commits"]) for k in subset) == meta[label+"_commits"], "Archive totals")
    return seen


def visits(meta, manifest, known):
    frozen = read(HERE / "first301.json")
    require(set(frozen) == set(CALLS) - {"free", "readout"}, "First 301 scope")
    require(meta["calls"] == CALLS and meta["business_rejections"] == REJECTIONS
            and sum(CALLS.values()) == meta["total_calls"] == 2360, "Call ledger")
    require(meta["visitors"] == dict(research=208, transfer=39, original=247, rows=36, unit=18,
            first301=301, free=48, before_readout=349, readout=24, returned=373, sealed=373), "Denominators")
    require(sum(v["seats"] for v in frozen.values()) == 301
            and sum(v["calls"] for v in frozen.values()) == 2001, "First 301 totals")
    count = calls = rejects = 0
    for k, z in {**meta["studies"], **meta["followups"]}.items():
        p = ROOT / z["folder"]
        n = STUDIES[k][1] if k in STUDIES else EXTRA[k][1]
        fields = dict(status="complete", planned=n, returned=n, sealed=n)
        require(z["entry"] == "replay.py" and all(z[a] == b for a, b in fields.items()), f"Completion: {k}")
        if k in frozen:
            old = frozen[k]
            require(old["commit"] in known and old["seats"] == n and old["dir"] == z["folder"]
                    and old["calls"] == CALLS[k] and old["errors"] == REJECTIONS.get(k, 0), f"Freeze: {k}")
            for field, filename in (("plan", "PLAN.md"), ("actions", "moves.jsonl")):
                part, path = {"unit": ("08", "unit/"), "rows": ("00", "rows/")}.get(k, (k, ""))
                require(old[field+"_sha256"] == manifest[part][path+filename], f"Frozen content: {k}")
        if k in STUDIES and k not in meta["included"]:
            continue
        summary = read(p / "summary.json")
        require(all(summary[a] == b for a, b in fields.items()), f"Published summary: {k}")
        if not n:
            require(not (p / "moves.jsonl").exists(), "Program-only visits")
            continue
        rows = (p / "moves.jsonl").read_text(encoding="utf-8").splitlines()
        require(len(rows) == n, f"Seats: {k}")
        c = e = 0
        for i, line in enumerate(rows, 1):
            row = json.loads(line, object_pairs_hook=unique)
            require(type(row["slot"]) is int and row["slot"] == i and row["returned"] is True
                    and row["sealed"] is True and type(row["errors"]) is int and row["errors"] >= 0
                    and isinstance(row["calls"], list) and row["calls"]
                    and all(isinstance(cmd, list) and all(type(v) is str for v in cmd) for cmd in row["calls"]),
                    f"Visit: {k}/{i}")
            c += len(row["calls"])
            e += row["errors"]
        require(c == CALLS[k] and e == REJECTIONS.get(k, 0), f"Call count: {k}")
        count, calls, rejects = count+n, calls+c, rejects+e
    actual = (count, calls, rejects)
    require(actual == ((373, 2360, 11) if meta["edition"] == "main" else (334, 2151, 2)), "Local totals")
    return actual


def findings(meta):
    def j(name):
        return read(HERE / (name+".json"))

    groups = j("chains")["groups"]
    require(set(groups) == set(CALLS) - set(EXTRA), "Chain coverage")
    chain = {}
    for k, z in groups.items():
        s = z["summary"]
        seats = []
        for line in z["lineages"]:
            steps = line["stages"]
            require(len(steps) == 3 and all(steps[i]["parent"] == steps[i-1]["D"] for i in (1, 2)),
                    "Only D passes to the next generation")
            seats += [steps[0]["parent"]] + [t[arm] for t in steps for arm in "ISD"] + list(line["final"].values())
            for prop in ("target", "loss", "restore", "sham_loss"):
                require(line[prop] == "".join(str(int(t[prop])) for t in steps), "Stage track")
        require(sorted(seats) == list(range(1, STUDIES[k][1]+1)), f"Lineages: {k}")
        chain[k] = dict(lineages=len(z["lineages"]), loss=s["loss"]["n"], restore=s["restore"]["n"],
                        three_restores=s["restore"]["all_three"], sham_loss=s["sham_loss"]["n"])
    require([chain[k]["loss"] for k in ("07", "08", "09", "10", "11", "E3")] == [8, 9, 9, 12, 9, 4],
            "Lost functions")
    require([chain[k]["restore"] for k in ("07", "08", "09", "10", "11", "E3")] == [7, 6, 0, 12, 9, 1],
            "Recovery definitions")
    r = j("return_paths")
    data = re.findall(r"const D=(.*);", (HERE / "return.html").read_text(encoding="utf-8"))
    orders = read(HERE.parent / "lab09/fourth/calibration.json")["seeds"]["359"]["batches"]
    require(len(data) == 1 and json.loads(data[0]) == dict(real=r["real"], alt=r["alternative"],
            orders=[dict(rows=b["rows"]) for b in orders]), "Circuit viewer data")
    require(r["tried"] == 756 and len(r["valid_paths"]) == 10
            and sum(bool(x["earlier"]) for x in r["valid_paths"]) == 8, "Circuit alternatives")
    for path in ("real", "alternative"):
        for event, order in zip(r[path], orders, strict=True):
            for word, measured in zip(event["output"], event["levels"], strict=True):
                bits = format(int(word, 16), "064b")[::-1]  # Input 0 occupies the low bit.
                require("".join(bits[i] for i in order["rows"]) == measured, "Circuit output")
    u = j("prices")["unit"]["rows"]
    a = j("rows/summary")
    b = j("readout/summary")
    mix = j("mix")["totals"]
    pred = j("outcome")["last"]["overall"]
    cost = j("choice")["totals"]
    past = j("past")
    scores = j("replace")["scores"]
    require(a["tests"] == [False, True] and j("outcome")["tests"] == [False, True]
            and b["tests"] == [False, False] and cost["tests"]["alternate"] is False,
            "Retain disconfirmed predictions")
    require(any(t["changes"] == "00101000" and t["D"] == 6 and t["Z"] == 8
                for t in past["fixed_witnesses"]), "Two changed histories")
    result = dict(chain=chain, strict_history_evidence={"research": [0, 16], "transfer": [0, 3]},
                  unrestricted_X=[scores[f"task_{i}"][-1]["count"] for i in range(3)],
                  unrestricted_XY=[scores[f"origin_{i}"][-1]["count"] for i in range(3)],
                  rows_CXXC=a["patterns"]["CXXC"], rows_CX_maps=len(set(a["CX_seeds"])),
                  unit_R=[sum(row["active"] for row in u if row["h"] == h) for h in (4, 5, 6)],
                  forced_old=j("keep")["totals"]["forced"], paid_equal=sum(mix[k]["old_pass"] for k in "KRXZ"),
                  reduced_mixed=sum(mix[k]["mixed_pass"] for k in "LB"),
                  forecast=[pred[k] for k in ("bench", "plain", "correct")], readout=b["totals"],
                  rush_hits_HDZ=[b["arms"][k]["hits"] for k in "HDZ"],
                  readout_remade_DZ=[cost["remade_D"], cost["remade_Z"]],
                  same_entry_histories=len(past["fixed_witnesses"]), gap_range=past["fixed"]["gap"])
    require(result == meta["findings"], "Summary and evidence differ")


def replay(meta):
    commands = 0

    def run(script, *args):
        nonlocal commands
        print("Running", script, *args, flush=True)
        r = subprocess.run([sys.executable, "-B", script, *args], cwd=ROOT,
                           capture_output=True, text=True, timeout=1200)
        if r.returncode:
            raise ValueError(f"{script} failed\n{r.stdout[-800:]}\n{r.stderr[-1600:]}")
        commands += 1
        return r.stdout

    for k in meta["included"]:
        run(f"wake/{STUDIES[k][0]}/fourth/replay.py")
    for folder, _ in EXTRA.values():
        run(folder + "/replay.py")
    run("wake/lab10/fourth/free/test_free.py")
    programs = [
        "material", "ties", "replace", "bench", "twins", "return_paths", "rush_rule",
        "recheck_observers", "keep", "support", "routes", "prices", "mix_check", "forecast",
        "mix", "fade", "rows/alternatives", "rows/damage", "readout/orders", "readout/one_cut",
        "readout/damage", "choice", "past", "readout/compare",
    ]
    if meta["edition"] == "main":
        programs.extend(["engineering", "paper"])
    for name in programs + ["chains"]:
        run("wake/fourth/" + name + ".py")
    for batch in ("1", "2"):
        early = run("wake/fourth/twins.py", "--emit", batch)
        require(json.loads(early) == read(HERE / f"twins-{batch}.json"), "Early circuit snapshot")
    return commands


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true", help="Inspect frozen evidence without running the studies.")
    args = parser.parse_args()
    require(sys.version_info[:2] == (3, 14) and __debug__, "Use ordinary Python 3.14 without -O")
    meta, manifest, n = inventory()
    known = history(meta, manifest)
    count, calls, errors = visits(meta, manifest, known)
    findings(meta)
    print(meta["edition"], n, "files including manifest,", count, "local seats,", calls,
          "calls,", errors, "business rejections.", flush=True)
    if meta["edition"] != "main":
        print("E1, E2 and E3 are indexed only. Use main to replay the engineering studies.")
    if args.check_only:
        print("Inventory and published counts checked. No study replay requested.")
        return
    runs = replay(meta)
    require(inventory() == (meta, manifest, n), "Evidence changed during replay")
    print("PASS", meta["edition"], runs, "offline commands. No private receipts or model calls used.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, IndexError, subprocess.TimeoutExpired) as exc:
        sys.exit("FAIL " + str(exc))
