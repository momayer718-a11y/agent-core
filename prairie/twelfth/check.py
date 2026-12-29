"""Audit the eight published snapshots in a full clone. Never execute branch code."""
from collections import Counter
import csv
from fractions import Fraction
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
FOLDERS = dict(zip("07 08 09 10 11 E1 E2 E3".split(),
                   "lab07 lab08 lab09 lab10 lab11 application shadow transfer".split(),
                   strict=True))
URL = "https://github.com/momayer718-a11y/agent-core/"


def git(*args, payload=None):
    return subprocess.check_output(["git", "-C", str(HERE), *args], input=payload)


def lines(*args):
    return git(*args).decode().splitlines()


def require(condition, *where):
    if not condition:
        raise ValueError("Mismatch: " + " ".join(map(str, where)))


def branch_files(ref, expected):
    entries = git("ls-tree", "--full-tree", "-r", "-z", ref).split(bytes([0]))
    require(entries.pop() == b"", "tree terminator")
    catalog = {}
    for entry in entries:
        info, name = entry.decode().split(chr(9),1)
        mode, kind, oid = info.split()
        require(mode=="100644" and kind=="blob" and name not in catalog, "file mode",name)
        catalog[name] = oid
    require(set(catalog) == set(expected) and "verify.py" in catalog, ref, "file inventory")
    request = "".join(v+chr(10) for v in catalog.values()).encode()
    stream = BytesIO(git("cat-file", "--batch", payload=request))
    for name, oid in catalog.items():
        identifier, kind, size = stream.readline().decode().split()
        require(oid == identifier and kind == "blob",ref,name,"identity")
        data = stream.read(int(size))
        require(len(data)==int(size) and stream.read(1) == bytes([10]),ref,name,"size")
        yield name, data
    require(not stream.read(1),ref,"trailing bytes")


COUNTS = (53, 299)


def check():
    manifest = json.loads((HERE / "branches.json").read_text())
    index = (HERE / "INDEX.md").read_text()
    results = (HERE / "RESULTS.md").read_text()
    require(manifest.keys() == FOLDERS.keys(), "branches")
    commits_seen = files_seen = links_seen = 0
    for key, record in manifest.items():
        path = "wake/" + FOLDERS[key] + "/prairie/twelfth"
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
        files = record["files"]
        links, lengths = [], {}
        for name, data in branch_files(head + ":" + path, files):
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
    obs = rows("07","observer.tsv")
    require(Counter(r["D"] for r in obs)=={"1":167,"2":21,"3":1}, "07 use")
    slips = rows("07","faults1.tsv")
    require(len(slips)==8564 and all(r["old"]=="0" for r in slips) and
            sum(int(r["instant"]) for r in slips)==3926, "07 slips")
    known = rows("07","inverse1.tsv")
    require(len(known)==8564 and sum(v["plainNormal"]=="-" and v["plainWrong"]=="012" for v in known)==7760,
            "07 residual evidence")
    outcomes = rows("07","merge1.tsv")
    require(Counter(r["ends"] for r in outcomes)=={"S":4686,"ST":3447,"T":431}
            and max(int(r["longest"]) for r in outcomes if r["longest"]!="-")==4
            and all(r["lasso"]=="-" for r in outcomes), "07 erasure")

# 08
    day = rows("08","days.csv")[-1]
    require([int(day[k]) for k in ("day","worlds","affected","tp","clamp_tp","live_only","clamp_only")]
            ==[10,8388608,7692320,7544944,3885696,3659248,0], "08 first ten days")
    mirror = rows("08","mirror.csv")
    amount = lambda value:Fraction(value.replace("_",""))
    require(len(mirror)==26 and all(amount(r["ceiling"])==1-amount(r["empty_gap"])/2 and
            amount(r["right"])==2*amount(r["shaft_rate"]) for r in mirror), "08 bound")
    shared = {int(r["K"]):r for r in mirror if amount(r["r"])==1 and r["d"]=="7"}
    require([round(amount(shared[x]["right"])*10000) for x in (6,9,12)]==[9390,5000,235] and
            [round(amount(shared[x]["ceiling"])*10000) for x in (6,9,12)]==[9985,5000,9985],
            "08 timing")
    fixed_stop = [r for r in rows("08","wear.csv") if r["K"]=="6" and r["d"]=="7"]
    require(len(fixed_stop)==1 and amount(fixed_stop[0]["far"])==1 and
            amount(fixed_stop[0]["near"])==Fraction(1,128) and
            round(amount(fixed_stop[0]["plain"])*10000)==3400 and
            round(amount(fixed_stop[0]["strict"])*1000000)==512008, "08 bend")
    diary = [r for r in rows("08","wear_diary.csv") if (r["K"],r["d"],r["kind"],r["drive"])==
             ("6","7","strict","0") and r["day"] in ("13","14")]
    require(len(diary)==6 and all(r["caught"]=="0" and r["slider"]=="1" and r["first_changed"]=="1"
            for r in diary if r["day"]=="13") and
            {r["device"]:(r["caught"],r["slider"]) for r in diary if r["day"]=="14"}==
            {"far":("2","0"),"plain":("2","1"),"near":("2","1")}, "08 turn after miss")
    swap = [r for r in rows("08","swap.csv") if r["K"]=="9"]
    on_a,on_b = ([r for r in swap if r["drive"]==s] for s in ("0","1"))
    require(len(on_a)==len(on_b)==23 and all(list(u.values())[2:13]==list(v.values())[2:13]
            for u,v in zip(on_a,on_b)) and on_a[-1]["changed"]=="1" and on_b[-1]["changed"]=="2",
            "08 equal outcomes different origins")

# 09
    sample = rows("09","solo_sample.csv")
    require(len(sample)==384 and all(x["end_H"]==x["end_M"]=="1" and x["cut"]=="0"
                                     for x in sample), "09 runs")
    transitions = rows("09","intervene.csv")
    paths = {(int(x["initial_k"]), int(x["edit"]), int(x["tick"])):x for x in transitions}
    require(len(paths)==len(transitions)==32, "09 cases")
    for bit in (0,1):
        for t in range(8):
            left,right = paths[1,bit,t],paths[7,bit,t]
            require(left["site"]==right["site"], "09 common schedule")
            if bit==0:
                require(left["H"]==right["H"], "09 visible movement")
    require(paths[1,1,7]["H"]=="3" and paths[7,1,7]["H"]=="2", "09 response")

# 10
    angle = [v for v in rows("10", "shift.csv") if v["group"] == "angle"]
    def correct_at(field):
        return sum(int(r["count"]) for r in angle if r[field] in ("both","site"))
    require(correct_at("plain")==262144 and correct_at("outcome")==786432 and
            sum(int(v["count"]) for v in angle if v["outcome"]=="both")==98304, "10 grip")
    require(sum(int(z["optimal"]) for z in rows("10","classes.csv"))==458986, "10 history")
    drift = rows("10","positive.csv")+rows("10","negative.csv")
    require(len(drift)==98304 and sum(v["port"]!=v["j"] for v in drift)==29150, "10 free speed")
    fooled = [z for z in rows("10","positive.csv") if z["fast"]=="0" and z["c"]=="6"]
    require(len(fooled)==2048 and all(z["port"]=="0"!=z["j"] for z in fooled), "10 synchrony")
    for i in range(8):
        band = rows("10","phase"+str(i)+".csv")
        require(len(band)==98304 and all(0<=int(r["wait"])<=3 and r["port"]==r["j"]
                                         for r in band), "10 replacement",i)

# 11
    arm = [r for r in rows("11", "wiring.tsv") if r["mode"] == "both"]
    require(len(arm) == 576 and all(r["observed"] == r["truth"] and r["8"] == r["next"]
            and all(int(a, 16) & int(b, 16) == int(b, 16)
                    for a, b in zip(r["8"].split("."), r["truth"].split("."))) for r in arm), "11 keep")
    require([sum(r[str(s)] == r["truth"] for r in arm) for s in range(4, 9)] ==
            [0, 0, 96, 216, 216], "11 exact")
    # Fix the first pass labels. A false pair survives exactly at fixed points
    # of the relative permutation in the return pass.
    import itertools
    perms = list(itertools.permutations(range(4)))
    ambiguous = Counter(sum(i==j for i,j in zip(x,y)) for x in perms for y in perms)
    require(ambiguous == Counter(int(r["errors"].split(",")[2]) for r in arm) and
            ambiguous == {0:216, 1:192, 2:144, 4:24}, "11 synchronous aliases")
    panels = [json.loads(s) for s in doc("11", "challenges.jsonl").splitlines() if '"roads"' in s]
    require(len(panels) == 576 and sum(r["same_again"] for r in panels) == 576 and
            [sum(r["loads"][j] for r in panels) for j in range(3)] == [576, 9216, 89472], "11 use")
    require([sum(r[t].get(key, 0) for r in panels) for t, key in
             (("delay", "live_lost"), ("delay", "live_repaired"), ("replay", "retained"),
              ("swaps", "2_worse"))] == [18432, 0, 2304, 3456], "11 failure")
    require(sum(sum(v for k, v in r["repeat"].items() if k.endswith("/0")) for r in panels)
            == 260928, "11 repeat")

# E1
    from itertools import combinations
    dishes = [json.loads(x) for x in doc("E1", "always.jsonl").splitlines()]
    ports = [e for v in dishes if v["n"] <= 28 for e in v["rows"]]
    require(len(dishes) == 395 and len(ports) == 20140 and sum(e[3] == "pass" for e in ports) == 1732
            and sum(e[3] == "pass" and e[1] == 0 for e in ports) == 60, "E1 fixed comparator")
    # Recover slot contacts from the outline, then follow every set of three light pieces.
    shape = [4,4,3,2,2,2,1]
    start = [4*i+j for i,n in enumerate(shape) for j in range(n)]
    slots = dict(zip(start,range(18)))
    pairs = []
    for step in range(4):
        after = {}
        for line in range([7,4][step%2]):
            cells = list(range(line,28,4)) if step%2 else list(range(4*line,4*line+4))
            if step < 2:
                cells.reverse()
            after.update(zip(cells,[slots[i] for i in cells if i in slots]))
        slots = after
        if 13 in slots and 17 in slots:
            pairs.append((slots[13],slots[17]))
    require(set(start)==set(slots), "E1 outline")
    order = {slots[c]:i for i,c in enumerate(start)}
    short = {u for u in order if order[order[order[u]]] == u}
    require(len(short)==3 and pairs[-1] == (11,5), "E1 port")
    elapsed = []
    for load in combinations(range(18),3):
        light = set(load)
        for turn in range(31):
            if light == short:
                elapsed.append(turn)
                break
            for u,v in pairs:
                if v in light and u not in light:
                    light.remove(v)
                    light.add(u)
            light = {order[i] for i in light}
    require(len(elapsed)==816 and max(elapsed)==30, "E1 all loads")

# E2
    tapes = [x for x in rows("E2", "tapes.csv") if x["n"] == "4" and x["cea"] == "001110"]
    require(len(tapes) == 1 and Counter(tapes[0]["sequence"].split("/")) ==
            {"0123": 326, "0321": 169}, "E2 order")
    trials = [x for x in rows("E2", "controls.csv") if x["n"] == "4"]
    # Four shifts of the target labels for each representative with T[0] == 0.
    for how, expected in (("given", 0), ("prefix", 3984), ("sorted", 2704432), ("no_write", 2548160)):
        group = [x for x in trials if x["case"] == how]
        require(len(group) == len({x["target"] for x in group}) == 6 and
                all(x["target"][0] == "0" and int(x["rounds"]) == 495 - (how == "prefix")
                    for x in group) and 4 * sum(int(x["initial"]) for x in group) == 3145728 and
                4 * sum(int(x["unfinished"]) for x in group) == expected, "E2", how)

# E3
    seat = [r for r in rows("E3","assemblies.csv") if r["connected"]=="1"]
    require(len(seat)==2418 and sum(int(r["first_decided"])>=0 for r in seat)==1938 and
            sum(int(r["class_size"])>1 for r in seat)==480, "E3 unassisted")
    require(sum(int(r["first_decided"])<0 and r["locked"]==r["truth"] for r in seat)==138,
            "E3 right wires with ambiguity")
    variants = rows("E3","orders.csv")
    delayed = [r for r in variants if r["policy"]=="three"]
    require(len(delayed)==2418 and sum(r["cohort"]=="open" for r in delayed)==480 and
            all(r["order_success"]==r["order_wired"]=="46656" for r in delayed), "E3 combined")
    fixed = [x for x in variants if x["policy"]=="six"]
    require(len(fixed)==2418 and all(x["order_success"]=="46656" for x in fixed), "E3 sixth beat")
    early = [x for x in variants if x["policy"]=="first" and int(x["order_success"])<46656]
    require(len(early)==132 and all(x["order_success"]=="31104" for x in early) and sum(46656-int(x["order_success"]) for x in early)==2052864, "E3 early")
    use = [r for r in rows("E3","uses.csv") if r["connected"]=="1" and r["method"]=="locked"]
    require([sum(int(r[c]) for r in use) for c in ("runs","perfect_reach","one_miss","two_miss","two_extra")]
            == [2418,2310,1032,3096,1032], "E3 service")
    changes = [r for r in rows("E3","transfer.csv") if r["policy"]=="three"]
    require(sum(int(r["runs"]) for r in changes)==112814208 and
            all(int(r[k])==int(r["runs"])*v for k,v in (("one_ok",30),("two_ok",60),("reach_ok",30))
                for r in changes), "E3 use after intervention")

# Figures checked independently of all branch entry points.
    print("Headline quantities on eight branches verified.")


# The rows in this figure are generated from motion.csv.
def drawing(events):
    ink,quiet,live,other = "#173c3e","#486365","#076054","#9a4519"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="670" viewBox="0 0 960 670" role="img">',
           '<title>换线后前八拍，两种等量来货引起的改接</title>',
           '<desc>起初挡片留左。上例两次溢出，挡片回中再留右。下例从不溢出，挡片始终留左。</desc>',
           '<rect width="960" height="670" fill="#fafaf6"/>',
           '<g font-family="system-ui, sans-serif" font-size="18" fill="'+ink+'">']

    def text(x,y,s,size=18,color=ink,anchor="start",weight=400):
        out.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{color}" font-weight="{weight}">{s}</text>')

    def box(x,y,w,h,fill,r=6):
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')

    text(32,43,"第 0 拍暗换接线，右侧从此受冲床带动",27,ink,"start",600)
    text(32,78,"七拍三次冲压　·　两路送料分别早到和晚到一拍　·　左边由旁机供料",18,quiet)
    for j,(kind,title) in enumerate((("0","旁机把整段节奏挪了三拍"),("2","旁机只把一次动作提前一拍"))):
        group = [r for r in events if r["label"]=="other_0_"+kind][:8]
        top = 103+j*263
        box(23,top,914,248,"#edf2ee" if j==0 else "#f5efe6",10)
        text(42,top+34,title,21,ink,"start",600)
        text(915,top+34,"左口封住，右边接替" if not j else "一直从左边取货",18,
             live if not j else other,"end",600)
        for i,s in enumerate(("换线后拍数","本机冲压","旁机冲压","左侧溢出","拍末挡片","本拍出料")):
            text(47,top+67+32*i,s,17,quiet)
        for x,r in enumerate(group):
            col=223+86*x
            text(col,top+67,r["t"],16,quiet,"middle")
            for row,field,tint in ((0,"hit",live),(1,"l",other)):
                stamp = top+93+row*32
                box(col-33,stamp-11,66,22,"#ffffff")
                if r[field]=="1":
                    if row:box(col-7,stamp-7,14,14,tint,2)
                    else:out.append(f'<circle cx="{col}" cy="{stamp}" r="7" fill="{tint}"/>')
                else:box(col-5,stamp-1,10,2,"#c1ceca",1)
            sp=sum(map(int,r["loss"][:2]))
            text(col,top+163,str(sp)+" 粒" if sp else "·",17,other if sp else quiet,"middle",600)
            g=int(r["after"])
            box(col-33,top+173,66,29,["#f4d8c7","#ffffff","#bce3d7"][g+1])
            text(col,top+194,["留左","居中","留右"][g+1],16,[other,ink,live][g+1],"middle",600)
            o=r["out"]
            source="双侧" if "1" in o[:2] and "1" in o[2:] else "右" if "1" in o[2:] else "左" if "1" in o else "—"
            text(col,top+227,source,17,ink,"middle")
    text(35,653,"拍末挡片决定下一拍谁能进料。已经进槽的余料仍然可以取走。",17,quiet)
    return chr(10).join(out+['</g></svg>',''])


def center():
    def data(name):
        with (HERE / (name+".csv")).open(newline="") as f:
            yield from csv.DictReader(f)

    def sums(rows, keys):
        c = Counter()
        for row in rows:
            c.update({k:int(row[k]) for k in keys.split()})
        return tuple(c[k] for k in keys.split())

    for layout in ("near_in", "far_in"):
        require(sums((r for r in data("feed") if r["layout"]==layout),
                     "follower independent both neither")== (3550,8449,848795,10238), "00 feed")
    require(sums(data("cart"),"eligible follower independent single_f single_i unknown")==
            (1008798,10563,17441,641,331,0), "00 cart")
    first = [r for r in data("first") if r["kind"]=="follower_one"]
    require([(r["t"], r["made"]) for r in first if r["made"]!=r["x"]] == [("2","0"),("4","1")]
            and first[4]["spill_r"]=="1" and first[4]["after"]=="-1", "00 single delay")
    require(sums(data("change"),"count phases pending")==(1008798,820517,1624), "00 change")
    extra = list(data("extra"))
    require(len(extra)==1624 and all(r["mirror"]==r["side"]=="1" for r in extra)
            and max(int(r["pre_after"])+int(r["period_after"]) for r in extra)==2765, "00 extended")
    for letter,all_start,wheels in [("f",806,110),("i",416,90)]:
        cases = [r for r in data("shapes") if r["strict_"+letter]==r["n"]]
        require(len(cases)==all_start and len({(v["n"],v["word"]) for v in cases})==wheels,
                "00 all phases",letter)
    require(len(list(data("presses")))==806 and
            all(int(v["all"]) < int(v["different"]) for v in data("presses")), "00 single path")
    require(sums((r for r in data("offsets") if r["same"]=="0"),
                 "period mirror phase wrong mixed unknown")==(201048,59369,16896,94585,30198,0),
            "00 offset totals")
    key = lambda x:tuple(int(x[k]) for k in ("n","word","a","cap","h"))
    geometry = {}
    for mode,label,total,live,strict,loose,same,distinct in (
        ("0","split",3945,43849,628,1563,148509,(10800902,8377603,2046421,339131,37747)),
        ("-1","short",3522,39635,0,0,139953,(10376092,4459346,4962846,781739,172161)),
        ("1","long",3671,41408,0,0,144323,(10697162,5422437,4328338,774899,171488))):
        rows = [v for v in data("load") if v["mode"]==mode]
        require(len(rows)==186 and sums(rows,"live fixed mixed uniform unknown common_unknown")==
                (live,0,111444-live,total,0,0), "00 cold")
        grades = {key(v):int(v["rank"]) for v in data("tracks") if v["mode"]==mode}
        geometry[mode]=grades
        require((len(grades),sum(a==1 for a in grades.values()),sum(a<=2 for a in grades.values()))
                == (total,strict,loose), "00 rankings")
        group = Counter()
        outcomes = {}
        for length in ("small","eleven"):
            for v in data(label+"_"+length):
                p,a,b,c,d,e = [int(v[name]) for name in "period mirror phase wrong mixed unknown".split()]
                ident = int(v["same"])
                require(p==a+b+c+d and e==0 and (not ident or c==p), "00 phase accounting")
                k=key(v)
                r=int(v["r"])
                state=outcomes.setdefault(k,[0,1,0])
                require(r==state[0] and r<p and v["mode"]==mode, "00 order")
                state[0]+=1
                state[2]=p
                if ident:
                    group[0]+=p
                else:
                    state[1]=max(state[1],1 if a==p else 2 if a+b==p else 3)
                    group.update(dict(enumerate([p,a,b,c,d],1)))
                    if k==(7,21,3,1,1):
                        group[6]+=a
        require(group[0]==same and tuple(group[i] for i in range(1,6))==distinct and
                group[6]=={"0":42,"-1":30,"1":33}[mode], "00 twins")
        require(outcomes.keys()==grades.keys() and all(i==p and grades[k]==a for k,(i,a,p)
                in outcomes.items()), "00 offset ranks")
    common = set.intersection(*(set(g) for g in geometry.values()))
    require(len(common)==3204 and Counter(geometry["0"][k] for k in common)=={1:296,2:901,3:2007},
            "00 paired")
    good = sorted(k for k,v in geometry["0"].items() if v==1)
    require(good[0]==(7,11,3,1,1) and min(k for k in good if k in common)==(7,21,3,1,1)
            and len({k[:2] for k in good})==125, "00 first devices")
    stress = list(data("stress"))
    require(len(stress)==35 and all(key(r)==good[0] for r in stress)
            and sums((r for r in stress if r["r"]=="-1"),"period mirror phase wrong mixed unknown")
            ==(196,177,0,19,0,0), "00 broader test")
    require({r["v"]:int(r["wrong"]) for r in stress if int(r["wrong"])}==
            {"0001110":7,"0010110":7,"0010101":6,"0001101":6}, "00 blind patterns")
    events = list(data("motion"))
    def panel(kind):
        series = [r for r in events if r["label"]=="other_0_"+kind]
        require([int(r["t"]) for r in series]==list(range(len(series))), "00 motion timing")
        return series
    a,b = panel("0"),panel("2")
    require([r["after"] for r in a]==["-1"]*3+["0"]+["1"]*10 and
            [r["after"] for r in b]==["-1"]*8 and
            all(r["loss"]=="0000" for r in b), "00 final gate")
    require((HERE/"contact.svg").read_text()==drawing(events), "00 diagram")
    print("Central cases, matched geometries, all offset counts and draw order verified.")


if __name__ == "__main__":
    check()
