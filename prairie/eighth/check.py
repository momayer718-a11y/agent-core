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


COUNTS = (50, 215)


def check():
    manifest = json.loads((HERE / "branches.json").read_text())
    index = (HERE / "INDEX.md").read_text()
    results = (HERE / "RESULTS.md").read_text()
    require(manifest.keys() == FOLDERS.keys(), "branches")
    commits_seen = files_seen = 0
    for key, record in manifest.items():
        path = "wake/" + FOLDERS[key] + "/prairie/eighth"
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

    # A present one-bit measure and a stale full reading (07).
    cells=rows('07','cells.tsv')
    require([sum(int(r[k]) for r in cells) for k in ("cuts","hit","nofix")]==
            [4517205,2944978,1196],"07 resistance cells")
    cut=rows('07','delay.tsv')
    selected=cut[66]
    require(len(cut)==1196 and selected["beta"]=="RRL|RRRRRQRRL" and
            (selected['H'],selected['q'],selected['dim'])==("9","9","2"),"07 crossing")
    bit=rows('07','sensors.tsv')
    require(len(bit)==844 and len({r['case'] for r in bit})==76 and
            all(r['same']==r['bit5']=="1" and r['lag5']=="0" and r['lag'].endswith('!')
                for r in bit),"07 sensors")
    follow={(v["case"],v["phases"]):v["both"] for v in rows("07","resolved.tsv")}
    require(len(follow)==3128,"07 late completion count")
    for target in ('x','five'):
        outcomes=Counter()
        pending=follow.copy()
        negative=[]
        for v in rows('07','schedules.tsv'):
            if v['target']!=target:
                continue
            group=v['phases']=='*'
            result=v['feasible']
            if result=='cut':
                result=pending.pop((v['case'],v['phases']))
            outcomes[group,result]+=1
            if result=='no':
                negative.append(cut[int(v['case'])-1])
        require(not pending and outcomes=={(True,'yes'):48,(True,'no'):28,(False,'yes'):4328},
                "07 phase coverage",target)
        require(all(int(r['dim'])<2 for r in negative) and
                sum(int(r['clean']) for r in negative)==24,"07 boundary")

    # Two fresh requests per day (08). The tail probability is distinct from a finite survival rate.
    a=rows("08","arrivals.csv")
    q=1-(1-Fraction(4,9))**2
    panel=[r for r in a if r["jobs"]=="2" and r["arc"]=="4/9"]
    require(len(a)==110 and len(panel)==10 and q==Fraction(56,81),"08 arrivals")
    require(all(Fraction(r["q"])==q and Fraction(r["infinite_survival"])==1-2*(1-q)/q
                and Fraction(r["clipped_survival"])==0 for r in panel),"08 survival")
    last=next(r for r in panel if r["M"]=="1024")
    require(Fraction(last["clipped_boats"])>3*10**34 and
            Fraction(last["alive_after_M"])>Fraction(3,28),"08 finite horizon")
    mr=next(r for r in rows("08","traces.csv") if r["m"]=="6")
    require(int(mr["compared"])==int(mr["alive"])+int(mr["dead"])==2**int(mr["roles"])==524288,
            "08 fixed absences")
    means=[Fraction(r["F_exact_small"]) for r in rows("08","means.csv") if r["m"]=="6"]
    require([round(x*100) for x in means]==[2464737,3002],"08 expected crossings")

    # Pump and sorting line (E1). Explore all orders from the five-item example independently.
    initial="52431"
    colour=dict(zip("12345","01101"))
    def move(a,j):
        return a[:j]+a[j+1]+a[j]+a[j+2:]
    def search(a,arm,n):
        successors=[(move(a,j),arm,n) for j in range(4)
                    if j!=1-arm and a[j]>a[j+1]]
        if int(colour[a[1]])!=arm:
            successors.append((a,1-arm,n+1))
        if not successors:
            return {(a,n)}
        return set().union(*(search(*s) for s in successors))
    require(search(initial,1,0)=={("12345",2)},"E1 all allowed orders")
    def raw(a,mask):
        exits=set()
        for j in range(4):
            if a[j]>a[j+1]:
                hit=(colour[a[j]]!=colour[a[j+1]]) and ((mask>>j)^(mask>>(j+1)))&1
                exits.update(v+hit for v in raw(move(a,j),mask))
        return exits or {0}
    levels=[raw(initial,m) for m in range(32)]
    require({min(x) for x in levels if len(x)==1}=={0,1,4,5} and 4 in levels[2],
            "E1 fixed contacts")
    wall=[json.loads(s) for s in doc("E1","wall.jsonl").splitlines()]
    require([sum(r[k] for r in wall if r.get("n")==7) for k in ("total","universal","C")]==
            [3175200,447710,2160],"E1 aligned tests")
    fixed=[json.loads(s) for s in doc("E1","fixed.jsonl").splitlines()]
    require(all(r["errors"]==0 for r in fixed) and
            sum(r["total"] for r in fixed if r["mode"]=="wide")==31536,"E1 fixed actuator")

    # Time order rather than the running count (09).
    lamp = [r for r in rows("09","lamp.csv") if (r["n"],r["k"],r["drive"])==("10","4","1")]
    by_time = {int(r["ticks"]):Fraction(r["accuracy"]) for r in lamp}
    require([by_time[t] for t in range(6)]==[Fraction(1,2)]*5+[Fraction(16800001,33600000)],
            "09 first five ticks")
    flashes = rows("09","flashes.csv")
    light = {r["word"]:(int(r["mass_k"]),int(r["mass_complement"])) for r in flashes
             if (r["n"],r["k"],r["ticks"])==("10","4","5")}
    require(len(light)==8 and all(light[w][0]==light[w[::-1]][1] for w in light),"09 reversal")

    # Four identical moving beads (10). Count each departure once.
    starts = rows("10","pool.csv")
    choices = rows("10","orbit.csv")
    for k, totals in [(3,(382459,5836,9414,698,0,0,0)),(4,(2800818,39079,62898,8716,3160,1108,64))]:
        a = [r for r in starts if int(r["k"])==k]
        b = [r for r in choices if (r["y"]=="0")==(k==3)]
        sums = tuple(sum(int(r[j]) for r in a) for j in ("total","eligible","departures"))
        counts = tuple(sum(int(r[j]) for r in b) for j in ("choices","meet_new","live","strict"))
        require(sums[2]==counts[0] and sums+counts[1:]+(sum(int(r["strict"])>0 for r in b),)==totals,
                "10 eligible histories",k)
    covered = [r for r in rows("10","cover.csv") if r["full"]=="1"]
    require([sum(int(r[k]) for r in covered) for k in
             "choices live entry_off_live phase_tests phase_live".split()]==
            [6010,6010,6010,242096,242096],"10 all removal times")
    trace = {(r["case"],int(r["t"])):r for r in rows("10","examples.csv")}
    for case,free,end in [("intact", "",23),("loss","",23),("free_C","C",8),
                          ("free_D","D",13),("free_CD","CD",8)]:
        # Walk absolute positions on the ten-slot circle without using stored gaps.
        carts = dict(A=0,B=4,C=5,D=9)
        if case!="intact":
            del carts["B"]
        stops = {z:2 if z=="A" else 0 for z in carts}
        motor,fast_until = 0,2
        for t in range(1,end+1):
            require(t<=fast_until+1,"10 early detachment",case,t)
            rate=3 if t<=fast_until else 2
            motor+=rate
            for z in carts:
                carts[z]+=int(t>stops[z])
            sync=''.join(z for z in carts if (carts[z]-motor)%10==0)
            if sync:
                fast_until=t+2
                for z in sync:
                    if z not in free:
                        stops[z]=t+2
            r=trace[case,t]
            require((int(r["speed"]),int(r["a"]),r["hits"])==(rate,fast_until+1-t,sync),
                    "10 status",case,t)
            for z in carts:
                require((int(r[z+"_gap"]),int(r[z+"_brake"]))==
                        ((carts[z]-motor)%10,max(0,stops[z]-t)), "10 position",case,z,t)
        require((end==fast_until+1)==bool(free),"10 last tick",case)
    require(trace["loss",3]["hits"]=="C" and trace["loss",5]["hits"]=="D" and
            trace["loss",7]["hits"]=="C" and not trace["free_C",7]["hits"],"10 handoff")

    # The single omitted clock tick (11).
    orders = {r["start"]:r for r in csv.DictReader(doc("11","rounds.txt").splitlines(),delimiter=" ")}
    require([int(orders["00123"][k]) for k in ("stop","near","far")]==[1,93,26],"11 orders")
    for omit,goal in [(True,[0,1,2,3,4]),(False,[1,1,2,3,4])]:
        v=[0,0,1,2,3]
        for t in range(25):
            j=t%5
            if (t or not omit) and (v[j]-1)%5 not in (v[j-1],v[(j+1)%5]):
                v[j]=(v[j]+1)%5
            if j==4:
                require(v==[(a+(0 if omit else t//5))%5 for a in goal],"11 clock",t,omit)

    # Two histories with equal current risk and different value of a measurement (E2).
    trials=rows("E2","second.csv")
    require([sum(int(r[k]) for r in trials) for k in ("histories","groups","conflicts")]==
            [70864,2320,12],"E2 equal-risk classes")
    pair=[r for r in rows("E2","paths.csv") if r["k"]=="0" and r["c"]=="8"]
    require(len(pair)==2 and all(r["reachable"]=="1" and r["p_zero"]=="1/2" and r["risk"]=="4"
                                 for r in pair) and
            [Fraction(r["gap"]) for r in pair]==[Fraction(13,20),-Fraction(31,10)],"E2 costs")
    panel=[r for r in rows("E2","drift.csv") if r["c"]=="8"]
    require(len(panel)==17 and Fraction(panel[0]["loss"])==Fraction(3557,128)
            and sum(Fraction(r["frozen"])>Fraction(r["none"]) for r in panel)==11,"E2 drift")

    # Identical electrical measurements, different internal currents (E3).
    ports=rows("E3","ports.csv")
    require(len(ports)==2 and all(ports[0][k]==ports[1][k] for k in ("input","far_voltage")),
            "E3 observations")
    require([Fraction(r["peak"]) for r in ports]==[Fraction(770,868),Fraction(776,868)],"E3 peaks")
    currents=rows("E3","currents.csv")
    for port,count in zip(ports,[0,2],strict=True):
        branch=[r for r in currents if r["port"]==port["port"]]
        require(sum(int(r["count"]) for r in branch)==2172 and
                sum(int(r["count"]) for r in branch if Fraction(r["current"])>Fraction(773,868))==
                int(port["above_limit"])==count, "E3 internal threshold")



    print("Eight independent checks on the published tables passed.")


def center():
    def table(name):
        with (HERE/(name+".csv")).open() as fp:
            return list(csv.DictReader(fp))

    def sums(rows,names):
        reduced=Counter()
        fields=names.split()
        for r in rows:
            reduced.update({k:int(r[k]) for k in fields})
        return tuple(reduced[k] for k in fields)

    first=table('first')
    labels='eligible left stayed both rescued harmed first reverse uses strong unknown'
    require(len(first)==1024 and sums(first,labels)==
            (219456,1770,18999,474,1296,18525,1770,396,0,0,0),"00 old pairs")
    require(sums([r for r in first if r["apart"]=="1"],labels)==
            (12932,58,8732,54,4,8678,58,10,0,0,0),"00 disjoint old pairs")
    active=[r for r in table("active") if r["leave"]=="0"]
    require(len(active)==1770 and len({r["ring"] for r in active})==69,"00 old cycles")
    bare=table("bare")
    require(len(bare)==4 and sums(bare,"budget active both strong cap control_unknown")==
            (97636328830,482048642,477964930,0,0,0),"00 incomplete panel")
    require(all(sum(int(r[k]) for k in "budget gap quiet active cap".split())==2**36
                for r in bare),"00 coverage")
    gate=table("gate")
    require(len(gate)==720 and sums(gate,"tables quiet uses unknown")==
            (4041920,5265,0,0),"00 relaxed clean")
    life=table("relay")
    require([(r["life"],int(r["uses"]),int(r["both"]),int(r["found"])) for r in life]==
            [("17",0,0,0),("18",0,0,0),("19",0,0,0),("20",230,144,1)],"00 transition")
    require(sums(table("handoff"),"bits prefix period miss mute")==
            (22548710705,12,36,20,52) and
            sums(table("cross"),"phase miss stop dry")== (24,16,16,16),"00 single board")
    early=table("bridge")
    families=table("team")
    require(len(early)==8 and len(families)==470 and len(table('trace'))==430,"00 early cases")
    require(sums(early[:4],"maps quiet uses strong")== (4041920,16803,0,0),"00 at sixteen")
    require(sums(early[4:],"maps uses both nodes leaves strong every")==(
            5884104,537,470,10681296,6908486,27053976,27053976),"00 at twenty")
    require(sums(early,"pending unknown halted unresolved")== (0,0,0,0),"00 timeouts")
    require(sums(families,"leaves strong every")==sums(table("mirror"),"leaves weight every")==
            (6908486,27053976,27053976),"00 timetables")
    field=table("twins")
    kept=table("visit")
    source=table("track")
    require(len(field)==32768 and len(kept)==2340 and len(source)==2292,"00 sample rows")
    expected={16:((1710777,12688,895,895,895,0),(100925,510,20,20,20,0),10,16,1,1),
              20:((1687963,22682,1445,1397,1397,0),(100907,949,60,54,54,0),27,33,3,3)}
    labels="eligible kept uses strong every unknown"
    for h,(total,apart,n,k,v,w) in expected.items():
        f=[r for r in field if int(r['life'])==h]
        require(sums(f,labels)==total and sums([r for r in f if r["apart"]=="1"],labels)==apart,
                "00 dry pairs",h)
        require(sums([r for r in f if r["early"]=="1"],"eligible strong")==
                (10860,0),"00 first two ticks",h)
        require({int(r["seed"]) for r in f}==set(range(350000,354096)),"00 seeds",h)
        q=[r for r in kept if int(r['life'])==h and
           all(int(r[x])>0 for x in "miss mute dry one stop ban".split())]
        a=[r for r in q if r["apart"]=="1"]
        for data,seeds,rings in ((q,n,k),(a,v,w)):
            require((len({r['seed'] for r in data}),len({r['ring'] for r in data}))==
                    (seeds,rings),"00 distinct paths",h)
        require(len(q)==total[3] and min(int(r["hit"]) for r in q)>2,"00 late starts")
        require(all(r["hits"]=="1" for r in q),"00 mature hits")
    short=[r for r in source if r['life']=="16"]
    require(Counter(r["source"] for r in short)=={"L":785,"HL":110}
            and all(int(r["first"])-int(r["hit"])==4 and r['inherited']=="1" for r in short),
            "00 old film")
    require(Counter(r['source'] for r in source if r['life']=="20")==
            {"L":913,"HL":145,"H":248,"-":91},"00 different origins")
    sample=next(r for r in kept if r["life"]=="16" and r["apart"]=="1")
    require(sums([sample],"seed heavy light hit target prefix period miss mute dry one stop ban")==
            (353280,14,128,22,3,9,12,15,21,15,9,9,9),"00 example")
    log=table("pulse")
    require([int(r['t']) for r in log if int(r['signal'])]==list(range(22,55,4)) and
            [int(log[21]['q'+str(i)]) for i in range(6)]==[9,13,0,15,7,0] and
            all(int(log[t-1]['lightcoat'])==1 for t in [10,18]) and
            int(log[19]['heavycoat'])==3 and
            [int(log[t-1]['lightcoat']) for t in [22,26,30,34,38]]==[5,3,1,5,3] and
            all((int(r['heavy'])<0)==(int(r['t'])>22) for r in log),"00 actual route")
    print("00 five studies: denominators, unresolved cases, timing and trace checked.")


if __name__=="__main__":
    check()
