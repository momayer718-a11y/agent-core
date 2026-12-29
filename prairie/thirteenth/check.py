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


COUNTS = (52, 353)


def check():
    manifest = json.loads((HERE / "branches.json").read_text())
    index = (HERE / "INDEX.md").read_text()
    results = (HERE / "RESULTS.md").read_text()
    require(manifest.keys() == FOLDERS.keys(), "branches")
    commits_seen = files_seen = links_seen = 0
    for key, record in manifest.items():
        path = "wake/" + FOLDERS[key] + "/prairie/thirteenth"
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

    def records(k,name):
        return [json.loads(r) for r in doc(k,name).splitlines()]

    def obj(k, name):
        return json.loads(doc(k, name + ".json"))
# 07. Keep the workpiece, reset or shift wear on the seats.
    wear=[z for z in rows("07","wear.tsv") if z["shift"]=="0"]
    require(len(wear)==18 and
            sum(int(z[k]) for z in wear for k in "S T plus minus zero stop other cut".split())==897336 and
            tuple(sum(int(z[k]) for z in wear) for k in ("S","T","cut"))==(44,44,0),"07 wear")
    runners=[z for z in rows("07","arrivals1.tsv") if z["shift"]=="0"]
    require(len(runners)==88 and sum(z["anyReady"]=="0" for z in runners)==52 and
            all(set(z["masks"].split(","))=={"0246","1357"} for z in runners),"07 alternating")
    main_products={(z["g"],z["L"],z["target"]) for z in runners}
    finished={(z["g"],z["L"],z["target"]) for z in rows("07","arrivals1.tsv")}
    require(len(main_products)==33 and main_products<finished,"07 shifted products")
    reset=rows("07","reset.tsv")
    require(len(finished)==len(reset)==40 and finished=={(z["g"],z["L"],z["target"]) for z in reset} and
            all(int(z["blankFrom"])>0 for z in reset),"07 synchronized loss")
    shift=rows("07","offset.tsv")
    require(tuple(sum(int(r[k]) for r in shift) for k in ("different","lost","new"))==(1966056,84,108),
            "07 redistribution")

# 08. A repeated date, an exclusive destination, and an eventual reset.
    recurrent=rows("08","return.csv")
    dates=rows("08","dates.csv")
    for label,summary in [("old",(22118400,5760,4672,192)),("other",(44236800,9504,7584,832))]:
        count=[z for z in recurrent if z["claim"]==label]
        chosen=[z for z in dates if z["claim"]==label]
        require(not any(int(z["every"]) for z in count) and
                (sum(int(z["worlds"]) for z in count),sum(int(z["some"]) for z in count),
                 sum(int(z["weight"])*int(z["same_cycle"]) for z in chosen),
                 sum(int(z["weight"])*int(z["alone"]) for z in chosen))==summary and
                sum(int(z["weight"]) for z in chosen)==summary[1],"08 recurrent",label)
    boards=rows("08","boards.csv")
    require(len(boards)==1728 and sum(int(z["closure"]) for z in boards)==1124756 and
            sum(int(z["fixed"])>1 for z in boards)==1680 and
            all(z["left"]=="1" for z in boards),"08 boards")
    erased=rows("08","erasure.csv")
    require([int(z["round"]) for z in erased]==list(range(1,117)) and
            all(sorted(z["order"])==list("123") for z in erased) and
            erased[-1]["remaining"]==erased[-1]["excess"]=="0","08 erasure")
    check_date=[r for r in rows("08","forget.csv") if r["L"]=="all" and r["claim"]=="old"]
    require(len(check_date)==1 and
            Fraction(check_date[0]["low12"])==Fraction(check_date[0]["high12"])==
            Fraction(97619915419,195910410240),"08 changing the order")

# 09. A missing contact at the first update and the cost of starting a ring.
    size=rows("09","contact_totals.csv")
    require(tuple(sum(int(z[k]) for z in size)
                  for k in ("classes","simulated","trials","still","slow","full","errors"))==
            (141,340671,77559441,76415289,351720,792432,0),"09 interruptions")
    begin=rows("09","totals.csv")
    require(tuple(sum(int(z[k]) for z in begin) for k in ("connected","connected_gap"))==
            (746468,343980),"09 survival and copies")
    starts=rows("09","launch.csv")
    require(len(starts)==2846 and all(r["S"]==r["predicted"] and r["goal"]==r["w"]
            and r["cut"]==r["error"]=="0" for r in starts),"09 external pushes")
    require({(int(r["rounds"]),int(r["S"]),int(r["off"])) for r in starts
             if r["n"]=="90" and r["goal"]=="30"}=={(1,30,90),(2,15,165)},"09 tradeoff")
    last=rows("09","reuse.csv")[-1]
    require([int(last[k]) for k in ("n","states","dormant","reached","arcs","full_positive")]==
            [9,19683,9417,19021,1106197,0],"09 single leaf")
    case=[z for z in rows("09","starts_other.csv") if z["graph"]=="six" and z["initial"]=="012201"]
    require(len(case)==1 and (case[0]["B"],case[0]["E"])==("1","2"),"09 six-point survivor")
    # Replay the four-vertex example from the local colour rule.
    switches=rows("09","switch.csv")
    for choice,block in [("none",None),("early",(0,0,1)),("late",(1,0,1)),("leaf",(0,1,3))]:
        state=[0,1,0,2]
        tracks=[q for q in switches if q["schedule"]==choice]
        for tick,z in enumerate(tracks):
            require(int(z["tick"])==tick and z["state"]=="".join(map(str,state)),"09 first step")
            edges=[edge for edge in [(0,1),(1,2),(0,2),(1,3)] if (tick,*edge)!=block]
            state=[(v+any((v+1)%3==state[j] for e in edges if i in e for j in e if j!=i))%3
                   for i,v in enumerate(state)]
        require(len(tracks)>=4 and (len(set(state[:3]))==3)==(choice=="early"),"09 triangle")

# 10. Actual load, equal counterweight, and actual shelving.
    initial = {(r["arm"],r["outcome"]):int(r["count"]) for r in rows("10","first.csv")
               if r["started_wrong"]=="1"}
    for supply in ["hook","empty","fixed","balance","cargo","friction"]:
        require(sum(n for (arm,out),n in initial.items() if arm==supply)==25920,"10 per arm",supply)
        require(initial.get((supply,"held"),0)==(17426 if supply in ("cargo","friction") else 0),
                "10 torque",supply)
    ring=rows("10","ring.csv")
    require(sum(int(r["count"]) for r in ring if r["arm"]=="moving" and r["top"]=="two" and r["final"]=="all")==1276,
            "10 after unloading")
    box=rows("10","shelves.csv")
    for arm,expected in [("empty",0),("constant",10152),("together",10152),("separate",14006)]:
        subset=[r for r in box if r["arm"]==arm]
        require(sum(int(r["count"]) for r in subset)==31104 and
                sum(int(r["count"]) for r in subset if r["result"]=="all")==expected,"10 shelves",arm)
    cycles=rows("10","cycles.csv")
    require((sum(int(r["count"]) for r in cycles),
             sum(int(r["count"]) for r in cycles if r["restarted"]=="1"),
             sum(int(r["count"]) for r in cycles if r["final"]=="0123"))==(3456,1728,888),"10 quiet trap")

# 11. Reverse the shelf allowance and count swapped inputs.
    racks=records("11","shelves.jsonl")
    summary=racks[-1]
    table=summary["book"]
    for mode,stats in table.items():
        totals=Counter()
        for row in racks[:-1]:
            totals.update(row["book"][mode][0])
        require(totals==stats[0],"11 shelf totals",mode)
    require([summary["test"][k] for k in ("pairs","wait","four","at_u")]==[353202,97723,3669,211],
            "11 crossing")
    require(table["carry00"][0]["wait_neither"]==table["carry01"][0]["wait_replay"]==3669 and
            table["carry11"][0]["wait_both"]==table["carry10"][0]["wait_correct"]==97723 and
            table["carry10"][0]["early"]==211 and not table["follow10"][0].get("early"),"11 allowance")
    twins=records("11","twins.jsonl")
    aggregate=twins[-1]["counts"]
    require(sum(group["eligible"] for group in aggregate.values())==871397 and
            sum(group["paired"] for group in aggregate.values())==12 and
            aggregate["full"]["0/correct/replay"]==5 and aggregate["full"]["0/neither/neither"]==1 and
            sum(len(z["matches"]) for z in twins[:-1])==6,"11 interchange")

# E1. Count surviving guides from raw bit sets, including completely wrong permutations.
    runs={(z["folded"],z["points"],z["mode"]):z for z in records("E1","shop.jsonl")}
    require(len(runs)==36,"E1 shop")
    example=runs[True,3,"work"]
    require([(t,sum(k.bit_count() for k in flags)) for t,flags in example["changes"] if t in (-1,27,36,45)]
            ==[(-1,36),(27,16),(36,11),(45,6)],"E1 guides")
    require(example["scores"][1:]==[[48,120,0],[144,0,0]] and
            example["changes"][-1][1]==[32,16,8,4,2,1],"E1 handoff")
    require(runs[True,3,"reset"]["changes"]==example["changes"] and
            runs[True,3,"discard"]["scores"]==example["scores"],"E1 residual")
    for key in ("closed","idle","over","halt","locked"):
        trial=runs[True,3,key]
        require(trial["scores"][-1]==[24,120,0] and len(trial["changes"])==1,"E1 control",key)
    other=runs[False,1,"work"]
    require(other["scores"][-1]==[0,144,0] and set(other["changes"][-1][1])=={1<<i for i in range(6)},
            "E1 wrong permutation")

# E2. All explanations for the same six-state panel.
    controls=[r for r in rows("E2","trials.csv") if r["j"]=="143" and r["start"]=="0"]
    require([(r["all_seen"],r["certified"]) for r in controls if r["rep"] in ("0","1")]
            ==[("70","71"),("46","52")],"E2 acquisition")
    words={r["source"]:r for r in rows("E2","programs.csv") if r["j"]=="143"}
    require(words["F"]["answer"]=="refuse" and words["FKC"]["answer"]=="CKH","E2 decision")
    interpretations=rows("E2","readings.csv")
    whole=[r for r in interpretations if r["task"]=="composite" and r["j"]=="143"]
    part=[r for r in interpretations if r["task"]=="primitive" and r["j"]=="143"]
    require(len(whole)==len(part)==3 and len({r["map"] for r in whole})==3 and
            {r["word"] for r in whole}=={"CKH","KHC","HCK"} and
            {r["receiver_effect"] for r in whole}=={"030344"} and
            len({r["receiver_effect"] for r in part})==3,"E2 ambiguity")
    observations=rows("E2","trials.csv")
    require((len(observations),sum(z["certified"]!="-1" for z in observations),
             sum(z["all_seen"]=="-1" for z in observations))==(52992,49922,2930),"E2 observation limits")

# E3. Distinguish layouts, events, disjoint endpoints and transported water.
    baseline=rows("E3","baseline.csv")
    connected=[r for r in baseline if r["connected"]=="1"]
    require((len(baseline),len(connected),sum(int(r["class_size"])>1 for r in connected))==(6144,2418,480),
            "E3 previous undecided")
    cohort=[r for r in rows("E3","outcomes.csv") if r["alignment"]=="any" and r["cohort"]=="open"]
    require(tuple(sum(int(r[k]) for r in cohort) for k in ("runs","first_service","decided","new_flow"))
            ==(2880,2736,1416,1068),"E3 water")
    events=rows("E3","events.csv")
    first=[r for r in events if r["batch"]=="first"]
    require((len(events),len(first),sum(int(r["strict"]) for r in first),sum(int(r["strong"]) for r in first))
            ==(8028,3408,444,288),"E3 first")
    require(sum(int(r["strict"]) for r in events)==444,"E3 no later hits")
    far=[r for r in rows("E3","links.csv") if r["far"]=="1"]
    require(len(far)==444 and sum(int(r["strong"]) for r in far)==288,"E3 remote")
    require(all(not(set(r["e"]) & set(r["f"])) and int(r["gate_G"])==int(r["u"])+1==int(r["flow_G"])
                and r["amount_F"]==r["amount_I"] and r["gate_H"]=="-1" for r in far),"E3 counterfactual")
    require(Counter(int(r["u"])-int(r["t"]) for r in far)=={2:432,3:12},"E3 lag")
    require(len(set((r["frame"],r["wiring"],r["start"]) for r in far))==156,"E3 origins")
    flows=[r for r in rows("E3","flows.csv") if r["kind"]=="first_strong"]
    arrivals={key:min([int(r["t"]) for r in flows if r["branch"]==key and int(r["p0"])>0] or [-1])
              for key in "FGOIH"}
    require(arrivals=={"F":4,"G":5,"O":5,"I":4,"H":-1},"E3 first wet")
    proofs=rows("E3","certificates.csv")
    require(Counter(z["proof"] for z in proofs)=={"still":180,"moving":1284,"full":1416} and
            sum(len(z["rivals"].split())>1 for z in proofs)==1464,"E3 permanent ambiguity")
    require(sum(z["full_F"]=="0" and z["full_G"]=="1" for z in first)==624,
            "E3 resolved only after an exemption")
    strong=[z for z in far if z["strong"]=="1"]
    require(len(set((z["frame"],z["wiring"],z["start"]) for z in strong))==108 and
            [(z["t"],z["e"],z["u"],z["f"],z["amount_F"],z["gate_G"]) for z in strong[:1]]==
            [("1","24","3","05","1/64","4")],"E3 dry receiver")

# End of the table checks.
    print("Headline quantities on eight branches verified.")


def check_control(mask, root, source, target, first, b, c, d, slack, frames):
    """Second certificate for the six unloaded controls. Solve once at the initial condition."""
    from itertools import combinations
    ids = range(9)
    neighbors = [set() for _ in ids]
    for bit, (i,k) in enumerate(combinations(ids,2)):
        if mask >> bit & 1:
            neighbors[i].add(k)
            neighbors[k].add(i)
    require(target in neighbors[source] and c in neighbors[b] and d not in neighbors[b]
            and not neighbors[b].intersection((root,source,target)), "00 physical connections")

    # L y = 9 (v_initial - mean), set y[8] to zero.
    augmented = []
    for i in range(8):
        row = [len(neighbors[i]) if i==k else -int(k in neighbors[i]) for k in range(8)]
        augmented.append(list(map(Fraction,row)) + [Fraction(1 - 9*(i==root),2)])
    for i in range(8):
        pivot = augmented[i][i]
        require(pivot, "00 grounded Laplacian")
        augmented[i] = [v/pivot for v in augmented[i]]
        for k in range(8):
            if k!=i:
                w = augmented[k][i]
                augmented[k] = [x-w*y for x,y in zip(augmented[k],augmented[i],strict=True)]
    y = [row[-1] for row in augmented]+[Fraction(0)]
    require(all(sum(y[i]-y[k] for k in neighbors[i])==Fraction(1 - 9*(i==root),2)
                for i in ids),"00 potential")

    # The complete sequence of unloaded displacements is t * mean + y - P**t y.
    z = y
    active = [set(ids)-{i} for i in ids]
    deliveries = []
    for t,r in enumerate(frames,1):
        z = [((9-len(neighbors[i]))*z[i]+sum(z[k] for k in neighbors[i]))/9 for i in ids]
        x = [Fraction(17*t,18)+y[i]-z[i] for i in ids]
        require(all(x[i]*int(r["den"])==int(r[f"x{i}"]) for i in ids),"00 positions",t)
        for i in ids:
            active[i] = {k for k in active[i] if abs(x[i]-x[k])<=slack}
            if len(active[i])==1:
                deliveries.append((i,active[i].pop(),t))
        require(sorted(active[b])==list(map(int,r["active_b"].split())),"00 unbroken wires",t)
    require(deliveries==[(source,target,first)] and {c,d}<=active[b],"00 only first job")
    # P is row stochastic. Its powers can never increase this range.
    spread = max(z)-min(z)
    require(all(abs(y[i]-y[k])+spread<=slack for i in ids for k in active[i]),
            "00 future displacement bound")


def drawing(events):
    """The same wiring, an external motor and two clearances, all read from disk trajectories."""
    lookup = {(int(r["j"]), int(r["coupled"]), int(r["tick"])):r for r in events}
    ink, hint, green, red = "#102f39","#47616b","#086951","#a1401e"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="704" viewBox="0 0 960 704" role="img" aria-labelledby="hd desc">',
           '<title id="hd">第三只盘会交给谁</title>',
           '<desc id="desc">同一副飞轮架。另供动力，两条线始终一样。让二号实际承担工作，两条线分开，余量决定哪条线先断。</desc>',
           '<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif">']
    def box(x,y,w,h,c,r=0):
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
    def label(x,y,z,size=18,c=ink,anchor="start",weight=400):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{c}">{z}</text>')
    box(0,0,960,704,"#f5f7f4",18)
    label(34,47,"第二只盘由谁带，第三只盘往哪去？",29,ink,"start",700)
    label(926,43,"图 659　/　六轮",17,hint,"end")
    box(94,191,772,4,"#97abb1")
    box(478,100,4,94,"#97abb1")
    for i,x,y in [(4,94,193),(1,287,193),(0,480,193),(2,673,193),(3,866,193),(5,480,105)]:
        col = green if i in (5,2,4) else ink
        out.append(f'<circle cx="{x}" cy="{y}" r="26" fill="{col}"/>')
        label(x,y+8,str(i),23,"white","middle",700)
    label(524,112,"起点，带起第一只盘",18,green)
    label(287,120,"1 号送第三只盘",19,ink,"middle",600)
    label(287,147,"拉线搭向 4 和 3",17,hint,"middle")
    label(866,120,"3 号送第二只盘",19,ink,"middle",600)
    label(866,147,"拉线搭向 2 和 0",17,hint,"middle")
    label(94,250,"邻轮",17,green,"middle",600)
    label(673,250,"接到第二只盘",17,green,"middle",600)
    label(866,250,"间接轮",17,hint,"middle",600)
    label(34,301,"动力与余量",17,hint)
    label(269,301,"1 号与两端的位移差，单位为格",17,hint)
    label(750,301,"第三只盘",17,hint)
    for i,(j,coupled,tick,title,fate) in enumerate([(10,0,18,"另供动力","继续等"),(10,1,18,"2 号出力","交给 4，送对"),(8,1,15,"2 号出力","交给 3，送错")]):
        y=316+104*i
        row=lookup[j,coupled,tick]
        box(20,y,920,94,"#ffffff",10)
        label(35,y+37,title,20,ink,"start",600)
        label(35,y+69,"余量 "+("5/8" if j==10 else "1/2")+"　·　第"+str(tick)+"拍",16,hint)
        for k,wheel in enumerate([4,3]):
            shift=abs(int(row["x1"])-int(row["x"+str(wheel)]))
            value=shift/int(row["den"])
            cut=shift*16>j*int(row["den"])
            tint=red if cut else green if coupled else hint
            line=y+29+36*k
            label(269,line+6,"到 "+str(wheel),17)
            box(318,line-7,280,14,"#e9eeec",4)
            box(318,line-7,round(400*value,2),14,tint,4)
            label(613,line+6,format(value,".5f")+(" 断" if cut else ""),17,tint)
        box(317+25*j,y+13,2,68,ink)
        label(750,y+55,fate,21,[hint,green,red][i],"start",600)
    label(34,666,"黑竖线标出拉线余量。超过才断，剩下的一条把盘送到自己那端。",18,ink)
    label(34,690,"横竖灰线表示飞轮间的直接传力。两处换向杆和拉线的布置由人提供。",16,hint)
    return chr(10).join(out+['</g></svg>',''])


def center():
    """Recount the five comparisons, including the two empty tables and the two figures' timelines."""
    def data(name):
        with (HERE / name).open(encoding="utf-8", newline="") as source:
            yield from csv.DictReader(source)

    def fields(row, names):
        return tuple(int(row[k]) for k in names.split())

    totals = {r["group"]: fields(r,"neighbor other both waiting total") for r in data("first.csv")
              if r["j"]=="0"}
    require(totals=={"all": (34624,9905,4265,168358,217152),
                     "radius": (8936,244,4185,65307,78672),
                     "matched": (1107,42,1581,17670,20400)}, "00 single switch")
    seq = list(data("disks.csv"))
    require(len(seq)==516 and drawing(seq)==(HERE/"contact.svg").read_text(), "00 short trace")
    for slack, tick, destination, when in [(8,6,3,15),(10,7,4,18)]:
        for coupled in (0,1):
            sample = [r for r in seq if fields(r,"j coupled")== (slack,coupled)]
            require([fields(r,"tick recipient") for r in sample if r["recipient"]]==
                    [(tick,2)]+([(when,destination)] if coupled else []), "00 six wheels")
            if not coupled:
                require(all(r["x3"]==r["x4"] and r["arms_1"]=="2" for r in sample),
                        "00 symmetry")
    pairs = list(data("pair_distance.csv"))
    strict = Counter()
    for row in pairs:
        if (fields(row,"far same_excluding_receiver")== (1,1) and row["first"]=="neighbor"
                and row["control"]=="waiting"):
            strict[row["load"]] += int(row["count"])
    require(strict=={"neighbor":140,"other":4,"waiting":32} and
            sum(int(z["count"]) for z in pairs)==131353 and
            sum(int(z["total"]) for z in data("pair_graph.csv"))==616848, "00 two switches")
    require(sum(1 for _ in data("fan_runs.csv"))==32256 and
            [fields(z,"tied split") for z in data("fan_twins.csv")]==[(31104,0),(10080,0)],
            "00 six identical fittings")
    require([fields(r,"n tied_pairs exception_pairs") for r in data("orbits.csv")]==
            [(6,1550,0),(7,12805,32),(8,137746,968),(9,2263500,23524)],"00 grouping")
    require([fields(r,"n locations split used wrong") for r in data("openings.csv") if r["scope"]=="remote"]
            ==[(6,0,0,0,0),(7,2304,292,18,2),(8,60288,7925,430,302),(9,229536,30961,1797,1560)],
            "00 larger frames")

    screens = list(data("screens.csv"))
    fresh = {fields(r,"mask root") for r in data("fresh.csv")}
    prefix = {int(r["mask"]) for r in data("candidates.csv") if r["n"]=="9"}
    require(len(screens)==len(fresh)==12553 and {fields(r,"mask a") for r in screens}==fresh
            and len({g for g,_ in fresh})==4923 and not any(g in prefix for g,_ in fresh),
            "00 unseen graphs")
    columns = "none several one_at_root one_indirect eligible_first geometry with_twin tests sites pairs"
    counts = [fields(r,columns) for r in screens]
    require(all(sum(r[:5])==48 for r in counts) and
            tuple(map(sum,zip(*counts,strict=True)))==(526111,26285,35172,6052,8924,6266,1086,990,1563,1697),
            "00 admissions")
    eligible = list(data("eligible.csv"))
    outcomes = list(data("outcomes.csv"))
    order = "mask a j s u first_time b c d"
    keys = [fields(z,order) for z in eligible]
    require(len(set(keys))==len(keys)==1697 and keys==[fields(z,order) for z in outcomes] and
            len({r[:3] for r in keys})==990 and len({r[:7] for r in keys})==1563, "00 paired records")
    require(Counter(r["status"] for r in outcomes)=={"earlier":1595,"together":22,"none":74,"neighbor":6}
            and sum(int(r["split"])>0 for r in outcomes)==1653 and
            sum(int(r["split"])>0 and r["status"]=="none" for r in outcomes)==70, "00 outcomes")
    hits = [r for r in outcomes if r["status"]=="neighbor"]
    require(len({r["mask"] for r in hits})==4 and
            not any(data("held_cases.csv")) and not any(data("held_ticks.csv")), "00 empty strict set")
    for r in hits:
        lo,hi = Fraction(r["closed_lower"]),Fraction(r["open_upper"])
        slack,margin = Fraction(int(r["j"]),16),Fraction(1,1024)
        require(r["control"]=="proved" and r["stable"]=="0" and lo<slack<hi and
                (slack-margin<lo or slack+margin>=hi), "00 slack")
    motion = list(data("motion.csv"))
    require(len(motion)==1536,"00 motion length")
    for i,r in enumerate(hits,1):
        mask,a,j,s,u,t,b,c,e,split,end = fields(r,order+" split next_time")
        for powered in range(2):
            trial = [z for z in motion if fields(z,"example local")== (i,powered)]
            require([int(z["time"]) for z in trial]==list(range(1,129)),"00 motion timing")
            if not powered:
                check_control(mask,a,s,u,t,b,c,e,Fraction(j,16),trial)
            issued = [(int(z["time"]),z["issued"]) for z in trial if z["issued"]]
            require(issued[:2]==[(t,f"{s}>{u}")]+([(end,f"{b}>{c}")] if powered else []),
                    "00 deliveries",i,powered)
            diff = next((int(z["time"]) for z in trial if z[f"x{c}"]!=z[f"x{e}"]),0)
            require(diff==(split if powered else 0) and t<split<=end and str(c)==r["recipient"],
                    "00 onset",i,powered)
            if i==1:
                require((s,u,t,b,c,e,split,end)==(3,7,31,1,6,4,33,40) and
                        [trial[n-1]["active_b"] for n in (31,33,37,40)]==
                        ["2 4 5 6"]*2+(["5 6",""] if powered else ["2 4 5 6"]*2),"00 first frame")
    print("Five central comparisons, six trajectories with controls and two empty tables verified.")


if __name__ == "__main__":
    check()
