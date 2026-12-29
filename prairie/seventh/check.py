"""Audit the eight published snapshots in a full clone. Never execute branch code."""
from collections import Counter
import csv
from fractions import Fraction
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


COUNTS = (50, 271)


def check():
    manifest = json.loads((HERE / "branches.json").read_text())
    index = (HERE / "INDEX.md").read_text()
    results = (HERE / "RESULTS.md").read_text()
    require(manifest.keys() == FOLDERS.keys(), "branches")
    commits_seen = files_seen = 0
    for key, record in manifest.items():
        path = "wake/" + FOLDERS[key] + "/prairie/seventh"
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
    require((commits_seen, files_seen) == COUNTS, "totals")
    print(len(manifest), "branches,", commits_seen, "commits,", files_seen, "files verified")
    figures(manifest)
    center()


def figures(manifest):
    """Cross-check the figures in the summary directly against the pinned tables."""
    def doc(k, name):
        r = manifest[k]
        return git("show", r["head"] + ":" + r["dir"] + "/" + name).decode()

    def rows(k, name):
        delim = "\t" if name.endswith(".tsv") else ","
        return list(csv.DictReader(doc(k, name).splitlines(), delimiter=delim))

    def obj(k, name):
        return json.loads(doc(k, name + ".json"))

    eligible, improved = [], []
    for start in (710000,720000,730000,740000):
        trial = rows("07", f"fresh{start}.tsv")
        require(len(trial)==1024, "07 batch", start)
        off = [r for r in trial if r["off"]=="1" and int(r["m"])>=2]
        eligible.append(len(off))
        improved.extend(r for r in off if Fraction(r["DL"])>0)
    require(eligible==[452,397,393,418] and sum(eligible)==1660, "07 eligible")
    require([r["id"] for r in improved]==["730260","740288"] and
            all(Fraction(r["riskA"])>Fraction(r["riskB"]) for r in improved), "07 early failure")
    require([round(100*Fraction(improved[1][k]),2) for k in ("riskB","riskA")]==
            [Fraction(283,100),Fraction(467,100)], "07 risk")

    arrangements = [v for v in rows("08","swap.csv") if v["family"]=="far" and v["n"]=="4096"]
    require(len(arrangements)==1,"08 calendar")
    reading = arrangements[0]
    require([int(reading[k]) for k in
             ("first","second","meeting_before","meeting_after","new_num","new_zero")]==
             [2057,3584,3839,3839,0,2057], "08 swap")
    require(round(100*Fraction(int(reading["old_num"]),2**int(reading["power"])),4)==
            Fraction("99.9637"), "08 remainder")

    two = obj("09","two")["census"]
    require(two["total"]==630 and two["both_plus_product"]==1,"09 full histories")
    register = obj("09","turn")
    readers = register["series"][3]["readers"]
    require(register["boards"]==5040 and register["pairs"]==52920,"09 seven pairs")
    require(round(100*Fraction(readers["5"]["accuracy"]),8)==Fraction("50.00005250")
            and Fraction(readers["6"]["accuracy"])==1,"09 blind reads")

    history = {(r["mode"],int(r["t"])):r for r in rows("10","family_trace.csv") if r["m"]=="28"}
    require(history["U",10]["stop"]=="1" and history["S",10]["stop"]=="0","10 delayed roller")
    require([history[q,13]["live"] for q in "US"]==["1","0"] and history["U",19]["use"]=="1",
            "10 change in order")
    runs = rows("10","family_cuts.csv")
    require(len(rows("10","mounts.csv"))==3528 and len(runs)==378 and
            all(r["skip"]=="7" and r["once"]=="26" and r["zeroU"]=="-1" for r in runs),
            "10 prescribed starts")
    meet = rows("10","fixed_entry.csv")
    total = rows("10","fixed.csv")
    require([sum(int(r[k]) for r in total) for k in ("n","entry","strong","strong_zero")]==
            [371384,len(meet),16,11] and sum(int(r["strong"]) for r in meet)==16,"10 enumeration")
    require([int(r["m"]) for r in meet if r["strong"]=="1" and r["queued"]=="0"]==[28],
            "10 no blocking among rollers")

    def words(label):
        return list(csv.DictReader(doc("11",label+".txt").splitlines(), delimiter=" "))

    pool = {(r["i"],r["j"]) for r in words("scans") if r["set"]=="M"}
    phases = [r for r in words("phases") if (r["i"],r["j"]) in pool]
    require((len(pool),len(phases),sum(int(r["q"])>0 for r in phases))==(324,3528,44),
            "11 fixed order")
    moving = sum(int(r["q"])==0 and int(r["left"])*int(r["right"])!=0 for r in phases)
    require(moving==1492, "11 current without contact")

    rates = Counter(x for r in words("rates") for x in r["states"])
    require(rates=={"0":88182,"1":37,"2":37,"3":3472}, "11 fixed speed")
    witnesses = words("ratepaths")
    require(len(witnesses)==74 and len({(r["i"],r["j"]) for r in witnesses})==17
            and all(r["fast"]=="B" for r in witnesses),
            "11 witnesses")
    equal = next(r for r in witnesses if [r[k] for k in ("i","j","fast","ratio","p","rem")]==
                 ["93","213","B","2","2","0"])
    require([int(equal[k]) for k in "period q0 l0 r0 q1 l1 r1".split()]==[24,2,4,2,0,4,2],
            "11 same net flows")

    inputs = [json.loads(line) for line in doc("E1","probe.jsonl").splitlines()]
    special = [e for row in inputs for e in row["edges"]]
    require((len(inputs),len(special),sum(not r["gate_pair"] for r in special),
             sum(len(r["lamp"])<len(r["gate"]) for r in special))==(1407,217,217,85),"E1 boundary")
    example = next(e for row in inputs if (row["x"],row["y"])==([2,2,2],[3]) for e in row["edges"]
                   if e["test"]==[4,5,6,7,8,13])
    require([len(example[k]) for k in ("lamp","gate")]==[2,3], "E1 decision")

    noise = obj("E2","noise")
    fixed = next(v for v in noise["fixed"] if v["e"]==1 and v["s"]==0)
    require(fixed["d"]==3 and
            [(r["length"],r["distance"],r["intersection"]) for r in fixed["boundaries"]]==
            [(324,2,2),(325,3,0),(326,4,0)], "E2 fixed tests")
    single = next(v for v in noise["adaptive"] if v["e"]==1 and v["s"]==0)
    require(all(single["cap"][k]["longest"]==281 and not single["cap"][k]["errors"] for k in "MO"),
            "E2 flipped result")
    tests = obj("E2","fault")["strategies"]
    require([max(p[0] for p in v["rounds"]) for v in tests]==[290,290,289,289] and
            all(not v["errors"] for v in tests),"E2 repeated address")
    pair = rows("E3","pair.csv")
    require(len(pair)==100 and all(0<Fraction(v["live_duration"])<2 and
            Fraction(v["cold_CD_gap_24"])>0 for v in pair),"E3 repeated openings")
    require(next(int(v["blow"]) for v in pair if int(v["cold_BC_hits"]))==6, "E3 initial contact")
    ledger = {k["case"]:Fraction(k["rejoin"]) for k in rows("E3","balance.csv") if k["cycles"]=="3"}
    require([round(ledger[k],3) for k in ("live","replay")]==
            [Fraction("1.814"),Fraction("2.116")], "E3 time to contact")
    print("Pinned branch figures matched.")


def center():
    def rows(name):
        with (HERE/name).open() as f:
            return [{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]

    data = rows("trial.csv")
    extended = {r["seed"]:r for r in rows("audit.csv")}
    require(len(data)==65536 and len(extended)==566,"first dry panel")
    require(sum(v["first"]==v["far"]==1 and v["step"]>0 for v in data)==1184,"strict starts")
    full = [extended.get(v["seed"],v) for v in data]
    eligible = [r for r in full if r["step"]>0 and r["first"]==r["far"]==1]
    require(len(eligible)==1184 and all(r["unknown"]==0 and r["live"]&3 in (0,3) for r in eligible)
            and sum(r["live"]&1 for r in eligible)==sum(r["live"]==63 for r in eligible)==72, "no benefit in initial sample")
    grid = rows("chain.csv")
    require(len(grid)==512 and all(r["eligible"]+r["excluded"]==144**2 for r in grid),"full grid")
    require([sum(r[k] for r in grid) for k in
             "eligible apart won lost strong apart_first off_strong censored".split()]==
            [219456,12932,528,68,68,0,0,0], "eligibility and contrasts")
    strong = [r for r in rows("echo.csv") if r["live"]==1]
    require(Counter(r["seed"] for r in strong)=={340076:16,340223:6,340333:18,340474:28} and
            all(r["off_normal"]>0 for r in strong),"early withdrawal")
    cycles = {r["ring"]:r for r in rows("ring.csv") if not r["old"]}
    require(len(cycles)==18 and sum(r["starts"] for r in cycles.values())==68,"orbits")
    stopped = rows("curve.csv")
    require(len(stopped)==sum(v["length"] for v in cycles.values())==888 and
            all(r["target_eventual"]==0 for r in stopped),"local withdrawal")
    require(Counter((cycles[r["ring"]]["seed"],r["all_live"]) for r in stopped if r["all_eventual"])
            =={(340474,1):480,(340474,0):48},"full withdrawal")
    missed = [r for r in rows("loop.csv") if r["ring"] in cycles]
    require(len(missed)==80 and all(r["tape_eventual"]==0 for r in missed),"recorded schedule")
    require(Counter((r["real_live"],r["real_eventual"]) for r in missed)==
            {(1,1):4,(0,1):25,(0,0):51} and
            all(bool(r["real_return"])==bool(r["real_eventual"]) for r in missed),"recovery")
    with (HERE/"trace.csv").open() as fp:
        t = {(r["rule"],int(r["time"])):r for r in csv.DictReader(fp)}
    require([t[q,120]["to_cell"] for q in ("all","target")]==["8","32"] and
            [t[q,135]["life"] for q in ("all","target")]==["16","0"], "fork at cell 2")
    require([t[q,6]["to_cell"] for q in ("real","tape")]==["10","34"] and
            t["tape",69]["life"]=="0","missed kick")
    print("Central counts and both timed examples matched.")


if __name__=="__main__":
    check()
