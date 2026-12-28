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


def check():
    manifest = json.loads((HERE / "branches.json").read_text())
    index = (HERE / "INDEX.md").read_text()
    results = (HERE / "RESULTS.md").read_text()
    require(manifest.keys() == FOLDERS.keys(), "branches")
    commits_seen = files_seen = 0
    for key, record in manifest.items():
        path = "wake/" + FOLDERS[key] + "/prairie/sixth"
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
    require((commits_seen, files_seen) == (38, 175), "totals")
    print(len(manifest), "branches,", commits_seen, "commits,", files_seen, "files verified")
    figures(manifest)


def figures(manifest):
    """Read selected counts and retell two examples without importing lab code."""
    def doc(key, name):
        entry = manifest[key]
        return git("show", entry["head"] + ":" + entry["dir"] + "/" + name).decode()

    def rows(key, name):
        return list(csv.DictReader(doc(key, name).splitlines()))

    counts = [json.loads(doc("07", k + "_counts.jsonl").splitlines()[0]) for k in ("first", "second")]
    require([r["counts"]["born"] for r in counts] == [8869,20577], "07 contacts")
    trace = json.loads(doc("07", "cadence.jsonl").splitlines()[2])
    require(trace[:2] == [4, "skip"] and trace[-1][-1] ==
            ["0130407", [0, [[0,6,7]]], [7, [[5,0,0]]]], "07 witness")

    route = rows("08", "carry.csv")[-1]
    require([route[k] for k in ("n","zero","predict","first","pair","bad_rounds")]
            == ["22","LL","1647756","1647756","LR","0"], "08 divergence")

    order = json.loads(doc("09", "order.json"))
    hist = Counter()
    for i,j,_,v,_,_,entries in order["records"]:
        # Total variation numerator conditional on both paths remaining through.
        x,y = order["weights"][i], order["weights"][j]
        require(2*v==sum(abs(a-b) for a,b in zip(x,y,strict=True)), "09 distributions", i,j)
        hist[v] += sum(n for _,n in entries)
    require(hist == {int(k):n for k,n in order["hist"].items()}, "09 histogram")
    total = sum(hist.values())
    require((total,total-hist[0])==(155925,152832), "09 advantage")
    middle = sorted(hist.elements())[total//2]
    require(Fraction(1,2)+Fraction(middle,2*3*96)==Fraction(13,24), "09 median")

    def rate(row,key):
        a,b,t = map(int,row[key].split("."))
        return Fraction(a,t),Fraction(b,t)
    diff = Counter()
    for r in rows("10","swap.csv"):
        off,once,take,give = (rate(r,key) for key in ("off","once","take","give"))
        require(take==once and give==off, "10 transplant")
        diff[(once[0]>off[0])-(once[0]<off[0])] += 1
    require(diff=={1:5724,-1:2168,0:18193}, "10 rates",diff)

    # Infer each signed move from successive boards, without reading direction labels.
    lines11 = doc("11","copies.txt").splitlines()[1:]
    require(len(lines11)==32 and all(line.split()[3:5]==["2","0"] for line in lines11), "11 copies")
    for path,net in zip(lines11[0].split()[-2:],([2,3,2,2],[0,1,0,0]),strict=True):
        old,flow,counts11 = "1100",[0]*4,Counter()
        for who,new in zip("BABABABAB",path.split(","),strict=True):
            i,j = [k for k in range(4) if old[k]!=new[k]]
            edge = i if j==i+1 else j
            flow[edge] += 1 if old[edge]=="1" else -1
            counts11[who,edge] += 1
            old = new
        require(flow==net and old=="1010" and
                [counts11[p,k] for p in "AB" for k in range(4)]==[1,2,1,0,1,1,1,2], "11 current")

    jobs = [json.loads(x) for x in doc("E1","order.jsonl").splitlines()]
    require(len(jobs)==272 and all((2*len(r["g"])+2)//3==r["p"]==r["expected"]
            and r["word"].count("2")==r["p"] for r in jobs), "E1 minimum shipments")

    # Recheck the eight groups with separate votes in the published example.
    def switches(offset,initial):
        states = [[set(initial)]+[set() for _ in range(7)]]
        for _ in range(16):
            prev = states[-1]
            states.append([{v for v in range(10)
                            if any(len(prev[(i-j)%8]-{v})>=8 for j in (offset,offset+1))}
                           for i in range(8)])
        return states
    plain,moving = [switches(i,range(9)) for i in (0,1)]
    require(all(0 in state[0] for state in plain), "E2 present")
    require([i for i,s in enumerate(moving) if 0 not in s[0]]==[1,2,3], "E2 gap")
    require(plain[7:]==moving[7:] and all(0 not in switches(i,range(1,9))[-1][0]
            for i in (0,1)), "E2 restart")

    trials = rows("E3","sample.csv")
    peaks = {(r["kind"],r["a"],r["b"]):Fraction(r["peak"]) for r in trials}
    require(len(peaks)==189 and all((value>=Fraction(206,1000))==(k[0]=="SF")
            for k,value in peaks.items()), "E3 crossing")
    require([round(float(peaks[k]),5) for k in [("F","3/5",""),("SF","1/5","3/5")]]
            ==[0.19685,0.21537], "E3 nominal peaks")

    def local(name):
        with (HERE/name).open(newline="") as f:
            return list(csv.DictReader(f))
    shifts = local("shift.csv")
    require(len(shifts)==len({r["seed"] for r in shifts})==53, "00 nominations")
    require((sum(int(r["options"])>0 for r in shifts),sum(int(r["matched"])>0 for r in shifts),
             sum(r["delay"]=="0" for r in shifts),sum(r["delay"]=="1" for r in shifts),
             sum(r["delay"]=="0" and int(r["matched"])>0 for r in shifts))==(39,34,29,0,24),
            "00 replacements")
    full = local("loop.csv")
    long = [r for r in full if int(r["m"])>=16]
    require([len(full),len(long)]+[sum(int(r[k]) for r in long) for k in ("send","hits","third","both")]
            ==[6720,1344,768,640,500,0], "00 waits")
    print("Selected figures and witnesses checked for all eight branches and the central study.")


if __name__ == "__main__":
    check()
