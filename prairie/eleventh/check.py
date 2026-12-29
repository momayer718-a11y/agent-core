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


COUNTS = (54, 325)


def check():
    manifest = json.loads((HERE / "branches.json").read_text())
    index = (HERE / "INDEX.md").read_text()
    results = (HERE / "RESULTS.md").read_text()
    require(manifest.keys() == FOLDERS.keys(), "branches")
    commits_seen = files_seen = links_seen = 0
    for key, record in manifest.items():
        path = "wake/" + FOLDERS[key] + "/prairie/eleventh"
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
        links, lengths = [], {}
        for name in files:
            data = git("show", head + ":" + path + "/" + name)
            require(hashlib.sha256(data).hexdigest() == record["files"][name], key, name)
            lengths[name] = data.count(b"\n") + int(bool(data) and not data.endswith(b"\n"))
            if name.endswith(".md"):
                links.extend(re.findall(r"\]\(([^)\n]+)\)", data.decode()))
        for link in links:
            target, mark, anchor = link.partition("#")
            require(target in lengths, key, link)
            if mark:
                require(re.fullmatch(r"L[1-9][0-9]*", anchor)
                        and int(anchor[1:]) <= lengths[target], key, link)
        links_seen += len(links)
        files_seen += len(files)
        commits_seen += len(history)
        print(key, head[:12], len(history), "commits,", len(files), "files")
    require((commits_seen, files_seen) == COUNTS, "totals")
    print(len(manifest), "branches,", commits_seen, "commits,", files_seen, "files verified")
    print(links_seen, "references within branch documents verified")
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

# 07
    old, exams = rows("07","return.tsv"), rows("07","exam1.tsv")
    require(len(old) == 718 and sum(int(r["strong"]) for r in old) == 0, "07 old")
    passed = [r for r in exams if r["bits"] == "7" * int(r["period"])]
    require(len(rows("07","focus1.tsv"))*6 == 17904 and len(exams) == 1382 and
            len(passed) == 236 and sum(int(r["period"]) for r in passed) == 1204 and
            len({(r["n"],r["t"]) for r in passed}) == 160 and len({r["n"] for r in passed}) == 102,
            "07 phases")
    changes = [r for r in rows("07","changes.tsv") if r["kind"] == "first"]
    require(len({(r["n"],r["t"],r["source"],r["C"]) for r in changes}) == 80 and
            all(r["wet"] == r["uses"] == "0" for r in changes), "07 replacement")
    require((changes[0]["n"],changes[0]["real"],changes[0]["replaced"]) ==
            ("2660","04366","03466"), "07 position")
    graphs = rows("07","reach.tsv")
    require(len(graphs)==708 and len({(r["n"],r["t"],r["source"],r["C"]) for r in graphs if int(r["gaps"])>0})==16 and
            not any(int(r["unused"]) for r in graphs), "07 recurrent")

# 08
    markets = rows("08","natural.csv")
    masses, onsets = rows("08","stationary.csv"), rows("08","onsets.csv")
    require([r["q"] for r in markets] == ["2","7","20"],"08 schedules")
    for r, per, days in zip(markets, [17804,1405379,2305135], [3375,75785,43412]):
        q = r["q"]
        p = {f:Fraction(v.replace("_", "")) for f,v in r.items()}
        require(p["orbits"]==153 and sum(Fraction(x["mass"].replace("_","")) for x in masses
                                       if x["q"]==q) == 1, "08 stationary",q)
        require(sum(Fraction(x["day_mass"].replace("_","")) for x in onsets
                    if x["q"]==q)==p["day_onset"], "08 onset",q)
        require(p["live_only"] + p["blocked_only"] + p["both"] + p["neither"] == 1 and
                p["blocked_only"] > p["live_only"] > p["strict"] > 0, "08 signed outcomes",q)
        require(p["per_onset"]*12==p["strict"] and p["day_onset"]*p["per_onset"]==p["day_strict"]
                and round(p["per_onset"]*10**13)==per and round(p["day_strict"]*10**15)==days,
                "08 units", q)
        if q=="7":
            require((round(10**6*p["live_only"]),round(10**6*p["blocked_only"]))==
                    (32967,83293), "08 same request")

# 09
    phys = rows("09","physical.csv")
    require(len(phys) == 33282 and Counter(int(q["n"]) for q in phys) == {3:6,9:510,15:32766},
            "09 full physical rings")
    require(all((1 if 2*int(q["K"])>int(q["n"]) else -1) == int(q["base_net"]) for q in phys)
            and sum(int(q["base_net"])*int(q["turn_net"])<0 for q in phys)==16641, "09 reversal")
    motion = rows("09","motion.csv")
    for rule in ("base","turn"):
        require(sum(int(q["states"]) for q in motion if q["version"]==rule) == 434784 and
                not any(int(q["stuck"]) for q in motion), "09 reduced",rule)
    travel = [r for r in rows("09","trace.csv") if r["K"]=="4"]
    require(len(travel)==8, "09 requests")
    for version, endpoint in [("base",-1),("turn",5)]:
        pos = hops = 0
        for s in travel:
            turn = s[version+"_hops"]
            hops += len(turn)
            pos += turn.count("+") - turn.count("-")
            require(pos==int(s[version+"_position"]) and pos%3==int(s["land"]), "09 path",version)
        require((hops,pos)==(19,endpoint), "09 endpoint",version)

# 10
    tests = rows("10","delay.csv")
    brakes = [r for r in tests if r["drive"]=="bend"]
    require(len(brakes)==4 and sum(int(r["cases"]) for r in brakes)==356604 and
            all(r["cases"]==r["exact"]==r["braked"] and r["silent"]==r["cut"]=="0" for r in brakes)
            and max(int(r["max_clear"]) for r in brakes)==20, "10 brake")
    require(sum(int(r["cases"])-int(r["exact"]) for r in tests if r["drive"]=="now")==3738,
            "10 early intervention")
    pinned=rows("10","pinned.csv")
    require(len(pinned)==13636 and all(int(r["pin"])<0 and r["holds_pin"]=="0" for r in pinned),
            "10 pinned")
    variants=rows("10","replays.csv")
    require(len(variants)==19200 and all(int(r["choices"])==2**int(r["k"]) for r in variants)
            and Counter(int(r["largest"]) for r in variants if r["k"]=="7")=={1:2388,2:12},
            "10 independent pause")
    potential=rows("10","exposure.csv")
    require(sum(int(r["shared_hits"]) for r in potential)==612000 and
            all(r["shared_hits"]==r["trials"] for r in potential),"10 common source")

# 11
    # 11. Read arrival times, residual state and return portion from the actual traces.
    traversals=[q.split() for q in doc("11","paths.txt").splitlines()]
    six=[tuple(map(int,q[1:])) for q in traversals if q and q[0]=="six"]
    require(six==[(4,14,1,1,4,1,1,32),(1,10,1,1,4,1,1,28),
                  (5,8,1,2,6,0,1,34),(0,22,1,1,0,0,1,28)], "11 route")
    starts=[i for i,q in enumerate(traversals) if q and q[0]=="six"]
    routes=[traversals[j+1:j+1+s[-1]] for s,j in zip(six,starts)]
    require(routes[0][13][3]==routes[1][9][3]=="000100" and
            [q[1:] for q in routes[0][14:]]==[q[1:] for q in routes[1][10:]]
            and routes[0][-2][3]=="000101","11 last switch")
    tests=[json.loads(q) for q in doc("11","renewal.jsonl").splitlines()]
    require(len(tests)==38 and sum(bool(r["strict"]) for r in tests[:-1])==17 and
            tests[-1]["all"]["renew"]==5 and tests[-1]["all"]["both_4"]==28,"11 sensitivity")
    choices=rows("11","controls.tsv")
    case=next(q for q in choices if [q[f] for f in ("group","h","w","r","extra","x")]==list("323114"))
    require(len(choices)==6588 and [case[f] for f in ("time","c_time","g","interrupt")]==
            ["14","10","tie","tie"], "11 stops")

# E1
    jobs = [json.loads(line) for p in "abc" for line in doc("E1","idle_"+p+".jsonl").splitlines()]
    jobs_by_board = Counter()
    outages = 0
    for job in jobs:
        for names, count in job["counts"].items():
            jobs_by_board[names[:2]] += count
        for *_, names, tests in job["tests"]:
            for board, phases in zip(names, tests):
                expected = "AB".index(board)+1
                for working, cut, placebo in phases:
                    require(working[1]==placebo[1]==expected and cut[:2]==[-1,0],"E1 removal")
                    outages += 1
    require(sum(jobs_by_board.values())==1270262 and jobs_by_board["AB"]==jobs_by_board["BA"]==326
            and jobs_by_board["AA"]==452067 and outages==20174,"E1 pairs and phases")
    idle = [json.loads(t) for t in doc("E1","shutter.jsonl").splitlines()]
    require(Counter(r[6] for r in idle)=={"ABb":140,"ABB":186,"BAb":140,"BAB":186},
            "E1 reversal and late operation")
    require(all(r[6][:2]=="".join(option[0][-1] for option in r[7]) and
                all(option[-1][-1]==r[6][2] for option in r[7]) for r in idle),"E1 early vs late")
    require({v[5]:v[6] for v in idle if v[:5]==[8,2,5,5,1]}=={4:"ABb",5:"BAb"}, "E1 one tick")
    switches=[o for r in idle for o in r[7] if len(o)>2]
    require((sum(len(o) for r in idle for o in r[7]),len(switches),
             sum(o[0][-1]+o[1][-1] in ("AB","BA") for o in switches))==(10458,1265,701),
             "E1 timings")

# E2
    switches=rows("E2","pauses.csv")
    require(len(switches)==112,"E2 control count")
    for n in range(2,5):
        for bank,threshold in (("S",1),("R",n-1)):
            tests=[r for r in switches if int(r["n"])==n and r["bank"]==bank and r["mode"]=="coin"]
            require(len(tests)==2**n and all((r["mask"].count("1")>=threshold)==
                    (int(r["almost_sure"])==n**(2*n)) for r in tests), "E2 pause counts",n,bank)
    require({r["mode"]:int(r["almost_sure"]) for r in switches if r["n"]=="4" and
            r["mask"]=="0001" and r["bank"]=="S"}=={"fixed":24576,"coin":65536},"E2 freeze")
    send,receive,p=[0,0,0],[0,0,0],0
    for x in (1,0,0,1,1,1,0,0,1):
        y=send[x]
        require(receive[y]!=x,"E2 chosen action")
        receive[y]=(receive[y]+1)%3
        send[x]=(send[x]+(x!=0 or p==2))%3
        if not x:
            p=(p+1)%3
    require([receive[y] for y in send]==list(range(3)), "E2 reconstructed nine misses")

    # E3. The external meanings of the two endpoints differ after a wiring offset.
    link = rows("E3","wiring.csv")
    end = rows("E3","physical.csv")
    require(len(link)==2 and len(end)==8192, "E3 size")
    for j,r in enumerate(link):
        e = [q for q in end if int(q["offset"])==j]
        stable = [q for q in e if q["stable"]=="1"]
        require(len(stable)==8 and len(e)==4096 and all(q["outcome"]=="Y" for q in e), "E3 recurrent",j)
        hits=sum(int(q["right_now"])+int(q["right_reverse"]) for q in stable)
        require((int(r["correct_keys"]),int(r["end_keys"]),int(r["correct_all"]),int(r["all_keys"]))==
                ((64,64,384,384),(0,64,128,384))[j] and hits==int(r["correct_keys"]), "E3 endpoint",j)
    frozen=next(r for r in rows("E3","counts.csv") if (r["rule"],r["q"],r["ticks"])==("brake","5","256"))
    require(round(1e6*int(frozen["network"])/int(frozen["total"]))==669257, "E3 finite time")

# End of the eight workspaces
    print("Eight sets of summary figures checked against the original records.")


def center():
    def table(name):
        with (HERE / (name + ".csv")).open(newline="") as src:
            return list(csv.DictReader(src))

    def add(rows, fields):
        return tuple(sum(int(r[f]) for r in rows) for f in fields.split())

    grid, effect, pair = table("grid"), table("effect"), table("pair")
    require(add(grid, "starts helpers fresh") == (5242880, 78115, 15769), "New boards")
    fresh = [r for r in effect if r["set"] == "absent"]
    require(len(fresh) == 1 and add(fresh, "spells saved lost mutual first strict_boards") ==
            (15769, 105, 37, 16, 16, 8), "New routes")
    peers = [r for r in pair if r["set"] == "same"]
    require(len(peers) == 1 and add(peers, "pairs higher equal lower unresolved") ==
            (1500, 73, 1357, 70, 0), "Peers with equal time left")
    starts, one = table("start0"), table("start1")
    require(add(starts, "starts censored all_seen") == (1572864, 342, 431515), "Initial states")
    require(add(one, "dry wet candidates cut_unknown dry_unknown") ==
            (8253490, 8253490, 0, 0, 0) and not table("wave"), "One missed contact")

    delay, balance = table("delay"), table("balance")
    expected = {2: (155341, 1695248, 2707859, 9258, 6422, 2410, 684, 37, 33),
                3: (286354, 2533774, 4056965, 15006, 11818, 4403, 804, 28, 24),
                4: (422831, 2972716, 4828196, 20158, 16518, 6610, 1090, 26, 22),
                8: (850186, 3105313, 5108063, 23348, 16589, 8077, 1020, 21, 17)}
    for k, want in expected.items():
        a = [r for r in delay if int(r["k"]) == k]
        b = [r for r in balance if int(r["k"]) == k and not int(r["zero_only"])]
        require(len(a) == 1536 and len(b) == 128, "Extended loss", k)
        require(add(a, "cases pending_before pending_after needed") == (8253490, 0, 0, want[2])
                and add(b, "unclear unknown_cut unknown_test") == (0, 0, 0), "Accounting", k)
        require(add(a, "no_contact with_aid") + add(b, "total saved lost r1 r4 r5 boards5") ==
                want, "Extended contact", k)
        require(all(sum(int(r[f]) for f in "saved lost both longer sooner tied".split())
                    == int(r["total"]) for r in b), "Outcomes", k)
    overall = [r for r in balance if r["k"] == r["zero_only"] == "0"]
    require(add(overall, "total r4 r5 boards5") == (16701083, 3598, 112, 89), "Pooled check")
    require(add(table("independent"), "outcome_blocks identified") == (1024, 3598), "Replication")

    def key(row):
        return tuple(int(row[f]) for f in "n id draw life a phase k b".split())

    witness = table("witness")
    strong = [r for r in witness if r["level"] == "5"]
    require(len([r for r in witness if int(r["level"]) >= 4]) == 3598 and
            len(strong) == len(set(map(key, strong))) == 112, "Identified cases")
    require(len({key(r)[:2] for r in strong}) == 89 and
            len({key(r)[:2] for r in strong if r["k"] == "2"}) == 33, "Boards")
    require(sum(r["a"] == "0" for r in strong) == 2, "Fixed site")
    inverse = [r for r in strong if r["a_final"] == "2" and r["b_final"] == "0"]
    require(len(inverse) == 32 and sum(r["k"] == "2" for r in inverse) == 12, "Return lost")
    changes = table("switch")
    require(len(changes) == 112 and set(map(key, changes)) == set(map(key, strong))
            and all(r["equal_films"] == r["all_same_on"] == r["all_same_off"] == "1"
                    and r["pose_on"] != r["pose_off"] for r in changes), "Vehicle transfer")
    require(key(strong[0]) == key(changes[0]) == (5, 2452, 1, 8, 11, 20, 2, 12), "First witness")
    require(add(changes[:1], "wet read car pose_on pose_off") == (20, 26, 0, 65, 27),
            "First turn")

    trace = table("trace")
    t = {(r["mode"], int(r["phase"])): r for r in trace}
    modes = "on off other block give take".split()
    require(len(t) == len(trace) == 864 and all((m, i) in t for m in modes for i in range(144)),
            "Replay inventory")

    def state(mode, i):
        r = t[mode, i]
        return (int(r["after0"]), int(r["after1"]), tuple(map(int, r["q_after"].split("."))))

    require(all(state(m, i) == state("on", i) for m in modes for i in range(20)), "Same rescue")
    require([int(t["on", i]["before1"]) // 4 for i in (9, 17, 18, 19, 20)] ==
            [12, 12, 7, 6, 11] and int(t["on", 17]["q_before"].split(".")[12]) == 1,
            "First rescue")
    require(state("on", 20)[:2] == state("off", 20)[:2] and
            [j for j, (a, b) in enumerate(zip(state("on", 20)[2], state("off", 20)[2]))
             if a != b] == [11], "Only one deposit")
    left, right = state("on", 26), state("off", 26)
    require(len(left[2]) == 25 and left[1:] == right[1:] and (left[0], right[0]) == (65, 27),
            "Two directions")
    require(all(state(a, i) == state(b, i) for i in range(26, 144)
                for a, b in [("on", "give"), ("off", "take"), ("off", "block")]), "Replay swaps")
    require(all(int(t["on", i]["before0"]) // 4 == 12 for i in range(29, 144, 4)),
            "Repeat visits")
    require(all(state(m, i)[2][12] > 0 for i in range(20, 144) for m in ("on", "other"))
            and all((state("off", i)[2][12] > 0) == (i < 33) for i in range(20, 144)),
            "Survival")
    require(state("on", 106) == state("on", 142) and state("off", 73) == state("off", 129)
            and all(state("off", i)[2][11] > 0 for i in range(73, 130)), "Recurrent states")
    cuts = table("gate")
    require(Counter((r["mute"], r["watch"]) for r in cuts) == {("11", "12"): 9, ("12", "11"): 9}
            and len({(r["mute"], r["phase"]) for r in cuts}) == 18
            and all(int(r["until_dry"]) > 0 for r in cuts), "Every active phase")
    print("Central counts, first rescue, transfer, and matched controls checked.")


if __name__ == "__main__":
    check()
