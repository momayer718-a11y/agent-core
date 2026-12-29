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


COUNTS = (51, 292)


def check():
    manifest = json.loads((HERE / "branches.json").read_text())
    index = (HERE / "INDEX.md").read_text()
    results = (HERE / "RESULTS.md").read_text()
    require(manifest.keys() == FOLDERS.keys(), "branches")
    commits_seen = files_seen = links_seen = 0
    for key, record in manifest.items():
        path = "wake/" + FOLDERS[key] + "/prairie/tenth"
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

    days=rows("07","days.tsv")
    for trial in 'ABCDE':
        require(Counter(r["diff"] for r in days if r["trial"]==trial and int(r["w"])>=0)
                =={"+":11,"=":31,"-":2},"07 same days",trial)
    strata={r["sample"]:r for r in rows("07","strata.tsv") if r["basis"]=="id"}
    require([int(strata["all"][k]) for k in ("histories","equal","shift","new","protect",
            "hold_not_protect")]==[48555,10643,18005,19907,4890,156],"07 repeated gaps")
    require([(int(strata[k]["histories"]),int(strata[k]["protect"]))
             for k in ("five","main","joint")]==[(5,0),(24,0),(718,39)],"07 exclusions")
    opening=rows("07","opening.tsv")
    retired=[r for r in opening if r["retired"]=="1"]
    require(len(opening)==718 and sum(r["sW"]!="inf" for r in opening)==39
            and len(retired)==8 and len({r["initial"] for r in retired})==4 and
            all(r["sW"]=="1" and r["strict_wins"]=="0" for r in retired),
            "07 once only")
    names={r["id"]:r["old"] for r in retired}
    calendar=[v for v in rows("07","calendar.tsv") if v["id"] in names]
    require([sum(int(r[k]) for r in calendar) for k in ("days","win","tie","equal_delta")]
            ==[44,22,22,0],"07 no equal-load opportunity")
    blocks=rows("07","blocks.tsv")
    require(len(blocks)==30 and {v["id"] for v in blocks}==set(names),"07 closed sets")
    for key,roads in names.items():
        moves={r["ready"]:r for r in blocks if r["id"]==key}
        seen=set()
        todo=["666660"]
        while todo:
            s=todo.pop()
            if s in seen:
                continue
            seen.add(s)
            r=moves[s]
            require(r["send"] in roads and r["following"] in roads and "X" in r["roads"]
                    and int(r["miss"][4])>0, "07 old routes still connect",key,s)
            todo.extend([r["normal"],r["after_pair"]])
        require(seen==moves.keys(),"07 all gaps reach closed set",key)
    speed=[r for r in rows("07","matches.tsv") if r["reason"]=="speed"]
    require(Counter((int(r["w_stable"])>int(r["u_stable"]))-
                    (int(r["w_stable"])<int(r["u_stable"])) for r in speed)=={-1:10,0:18,1:27},
            "07 equal loss")

    def cell08(filename, n=5, m=4):
        return [r for r in rows("08",filename)
                if int(r["n"])==n and int(r["m"])==m]
    original, = cell08("season.csv")
    require([int(original[k]) for k in ("words","any_strict","any_better","any_worse",
            "unit","strict","better","worse")]==[43046721,4057254,384,26496,33554432,
            88130457698304,19267584,991887360],"08 original trips")
    early = next(r for r in cell08("season_examples.csv") if r["event"]=="better")
    require([early[k] for k in ("P","F","experienced","control","reset")]==
            ["02 02 13 14","23 24 02 03","1","3","3"] and
            int(early["low"])<Fraction(257,512)*int(original["unit"])<=int(early["high"]),
            "08 erase residue")
    transfer=rows("08","transfer.csv")
    require(len(transfer)==9 and all(r["sign_switch_history"]==r["order_violation"]=="0"
            for r in transfer),"08 sign changes")
    require(all(int(r["better"])+int(r["equal"])+int(r["worse"])==int(r["eligible"])
            for r in transfer),"08 window totals")
    moved, = cell08("transfer.csv")
    joint=cell08("transfer_times.csv")
    require([int(moved[k]) for k in ("triples","eligible","better","worse","late_both",
            "better_but_paid_without_loss")]==[9316863432,13075044869603328,35859972096,
            339395395584,5110641992078592,2327592960],"08 new trips")
    require(sum(int(r["mass"]) for r in joint if int(r["experienced"])<int(r["control"]))==
            int(moved["better"]),"08 earlier")
    require(sum(int(r["mass"]) for r in joint if r["experienced"]==r["control"]=="5")==
            int(moved["late_both"]),"08 both censored")
    quicker=[v for v in joint if int(v["experienced"])<int(v["control"])]
    require(sum(int(v["mass"]) for v in quicker if v["control"]=="5")==30855364608 and
            sum(int(v["mass"]) for v in quicker if v["control"]!="5")==5004607488 and
            sum(int(v["paid_more_without_loss"]) for v in quicker)==2327592960,
            "08 right censoring and price")
    paid=next(r for r in cell08("transfer_examples.csv") if r["event"]=="better_but_paid_without_loss")
    require([paid[k] for k in ("N","experienced","control","loss_days","gain_days",
            "second_more","second_less")]==["14 24 34 34","2","5","0","8","2","2"],
            "08 cost transfer")
    diary={(v["sample"],v["arm"],int(v["day"])):v for v in rows("08","diary.csv")}
    def night(sample,arm,t):
        return diary[sample,arm,t]
    for t in range(10,18):
        e,c=[night("earlier",arm,t) for arm in ("experienced","control")]
        require(all(e[k]==c[k] for k in ("job","route","cost","visible","connected")),
                "08 visible history",t)
        if t==10:
            require(not e["visible"] and e["numerator"]!=c["numerator"],"08 empty map")
    for sample,paths in [("earlier",("1111","1011")),("later",("1011","1111"))]:
        for arm,path in zip(("experienced","control"),paths,strict=True):
            require("".join(night(sample,arm,t)["connected"] for t in range(16,21))
                    =="0"+path,"08 recovery window",sample,arm)
    require([[night("payers",arm,t)["cost"] for t in (19,20)]
             for arm in ("experienced","control")]==[["3","3"],["5","1"]],"08 two travelers")

    pairs = rows("09","two_counts.csv")
    require(sum(int(v["legal"]) for v in pairs)==42848 and
            all(v["order_sensitive"]=='0' for v in pairs), "09 unordered ports")
    channels = rows("09","channels.csv")
    require(len(channels)==135 and all(v["live_bad_states"]=='0' for v in channels),
            "09 arrival ports")
    cyc = rows("09","cycles.csv")
    require(len(cyc)==387 and len({r["n"] for r in cyc})==129,"09 sizes")
    mixed = [r for r in cyc if r["swap_first"]=="1"]
    require(len(mixed)==129 and
            all(r["line_action_ones"]==r["short_action_ones"]==r["w"] for r in mixed),
            "09 no action preference")
    require(sum(2*int(r["line_steady_ones"])>int(r["P"])>2*int(r["short_steady_ones"])
                for r in mixed)==122,"09 false preference")
    require([(r["n"],r["P"],r["line_action_ones"],r["short_action_ones"],
              r["line_steady_ones"],r["short_steady_ones"]) for r in mixed if r["n"]=="65535"]
            ==[("65535","60","20","20","36","22")],"09 worked example")
    require(all(3*int(r["line_min"])>=2*int(r["P"])>=6*int(r["short_max"])
                for r in cyc if r["swap_first"]=="0"),"09 recurring actions")

    rear = rows("10","punch_rear.csv")
    front = rows("10","punch_front.csv")
    require(len(rear)==len(front)==16380 and
            all(r["status"]=="fit" and r["frozen"]=="0" for r in rear),
            "10 last plate")
    varying=[r for r in rear if int(r["p"])>1]
    require(len(varying)==16332 and all(r["length"]==r["p"] and int(r["slip"])>0
                for r in varying),"10 minimal length")
    require(sum(r["status"]=="size" for r in front)==8536,"10 early punch")
    slips = rows("10","shifts.csv")
    require(Counter(int(r["step"]) for r in slips)=={j:1948 for j in range(1,5)},
            "10 offsets")
    for r in slips:
        n,p,j = (int(r[k]) for k in ("before","p","step"))
        require(n==p*j and int(r["length"])==p*(j+1) and int(r["off_length"])==n and
                int(r["misses"])>int(r["off_misses"]) and int(r["clean_from"])>int(r["off_ticks"]),
                "10 reversible punch removal")
    require(Counter(r["status"] for r in rows("10","long.csv"))=={"size":4,"fit":28},
            "10 censored offsets")

    def numbered(name):
        parts = [l.split() for l in doc('11',name).splitlines() if l.strip()]
        return [dict(zip(parts[0],r,strict=True)) for r in parts[1:] if r[0].isdigit()]
    straight = numbered("rail.txt")
    rotate = numbered("rotated.txt")
    require([sum(int(v[k]) for v in straight) for k in ("hidden","faster","on_time")]==
            [7176,100,0], '11 straight assemblies')
    require([sum(int(v[k]) for v in rotate) for k in
             ("hidden","fast","equal","slow","back","loop","lasting","punctual","remote_time")]
            == [210636,15844,140968,12926,35568,5330,9286,2196,34],'11 rotated assemblies')
    rules = [l.split() for l in doc('11','mechanism.txt').splitlines()]
    arms = {r[1]:int(r[3]) for r in rules if r and r[0]=='arm'}
    require(arms=={'no_cut':11,'experienced':8,'inhibit_3':11,'transplant_3':8,
                   'crop_after_3':8}, '11 interrupted delivery')
    require([(int(r[1]),*map(int,r[3:6])) for r in rules if r and r[0]=='family'] ==
            [(i,2*i-2,2*i+1,i+3) for i in range(3,65)],'11 extended track')

    e1 = [json.loads(line) for line in doc("E1","ring.jsonl").splitlines()]
    require([sum(r["counts"].get(k,0) for r in e1) for k in
             ["total","pulses","all_changed","changed_speed"]] == [32760,15050,13340,0],
            "E1 isolated wait")
    e1 = [json.loads(line) for line in doc("E1","contact.jsonl").splitlines()]
    def station(pattern, start):
        row=next(r for r in e1 if r["active"]==pattern)
        return row["records"][row["by_start"][int(start,2)-1]]
    require(station("000000","000101")==[0,6,2,2,4,0,6,0] and
            station("000001","000101")==[2,3,1,3,3,0,3,0] and
            station("00001","00011")[1:3]==[3,1] and
            station("11111","00011")[1:3]==[10,3],"E1 six and five stations")
    normal = {r["n"]:[r["records"][x] for x in r["by_start"]]
              for r in e1 if "1" not in r["active"]}
    counts = Counter()
    for r in e1:
        n, pattern, m = r["n"], r["active"], r["copies"]
        require(len(r["by_start"]) == 2**n - 2, "E1 seeds", n)
        for i, key in enumerate(r["by_start"], 1):
            _,period,items,short,long,triggers,together,_ = r["records"][key]
            k = min(i.bit_count(), n-i.bit_count())
            counts["pairs"] += m
            if "1" not in pattern:
                rate = Fraction(k,n)
            elif n >= 3*k:
                rate = Fraction(k,n)
                counts["silent"] += m
                counts["repaired"] += m*(normal[n][i-1][3] == 2)
                require(triggers == 0 and short >= 3, "E1 exit")
            elif "0" in pattern:
                rate = Fraction(1,3)
                require(short == long == 3 and triggers > 0, "E1 partial")
            else:
                rate = Fraction(n-k,2*n)
                counts["dense"] += m
                counts["counter"] += m*(together == 0)
            require(Fraction(items,period) == rate, "E1 rate", pattern, i)
    require(counts == dict(pairs=1394000,silent=518478,repaired=380386,dense=1222,counter=38),
            "E1 contacts", counts)

    stages = rows("E2","stages.csv")
    require([(int(r["n"]),int(r["tested"]),int(r["last"])) for r in stages]
            == [(3,1171875,58),(4,241864704,14900)],"E2 search")
    retained = rows("E2","retention.csv")
    require(Counter(r["n"] for r in retained)=={"3":58,"4":14900} and
            all(int(r["max_reads"])>=2 and r["robust"]=="0" for r in retained),
            "E2 repeat visits")
    require(any(r["links"]=="23324401" and r["tap"]=="2" and
                r["local"]=="0" for r in retained),"E2 distributed state")
    again = rows("E2","revisit.csv")
    require(Counter(r["cached"] for r in again)=={"keep":868,"lose":14070,"hang":20}
            and all((r["cached"]=="keep")==(r["changed"]=="0") for r in again),
            "E2 rereading")

    pairs = rows('E3','long.csv')
    require(len(pairs)==30 and len({r['B'] for r in pairs})==15,'E3 chamber census')
    primary = [r for r in pairs if r['B']==r['next']]
    control = [r for r in pairs if r['B']!=r['next']]
    require(all(int(r['on_same'])==65536 for r in control),'E3 same inlet')
    require([(sum(int(r[k]) for r in primary)) for k in ('sustained_gain','sustained_loss')]==
            [911,1252],'E3 different inlet')
    case = next(r for r in primary if r['B']=='29')
    require([int(case[k]) for k in ('on_better','on_same','on_worse',
                                    'sustained_gain','sustained_loss')]==
            [10859,44022,10655,428,362], 'E3 opposite ports')
    board = next(v for v in rows('E3','opposite.csv') if v['board']=='2546')
    require(tuple(int(board[k]) for k in ('post_A','time_A','time_B'))==
            (52999,18,106),'E3 2546')
    series = [v for v in rows('E3','series.csv') if v['board']=='2546' and v['B']=='29']
    warm = [v for v in series if v['history']=='hot']
    cold = [v for v in series if v['history']=='cold' and v['in_cycle']=='1']
    require(len(warm)==1 and warm[0]['start']==warm[0]['finish']=='52999' and
            warm[0]['latency']=='24' and len(cold)==13 and
            sum(int(r['latency'])>32 for r in cold)==4,'E3 cyclic delivery')

    print("Branch-specific evidence verified.")


def center():
    def table(file):
        with (HERE / (file + ".csv")).open(encoding="utf-8") as f:
            yield from csv.DictReader(f)

    first, second = list(table("first")), list(table("second"))
    require((len(first), len(second), sum(int(v["timed"]) for v in first),
             sum(v["dry"] == "-1" for v in second)) == (233,57,0,31),
            "Earlier tests")
    old = list(table("repeat"))
    require(Counter(v["trained"] for v in old) ==
            {"faster":316, "slower":434, "lost":341, "equal":19}, "Initial times")
    require(Counter(v["keep"].split("_")[0] for v in old if v["trained"]=="faster") ==
            {"A":142, "B":28, "offset":146}, "Stable or temporary")
    require(len({v["seed"] for v in old if v["repeatable"]=="1"})==19
            and sum(v["trained"]=="slower" and v["keep"]=="B" for v in old)==100,
            "Initial repeatability")
    require(all((v["first"],v["second"],v["third"])==("108","60","60")
                for v in old[:1]) and old[0]["seed"]=="361825", "First mirror")
    fresh = [r for r in table("episodes") if r["shift"]=="0"]
    require(Counter(v["outcome"] for v in fresh) ==
            {"faster":525, "slower":696, "lost":379, "equal":42}, "Fresh times")
    for q,n,expected in [(fresh,1642,[65,33,98,52]),
                         ([r for r in fresh if r["blind"]=="1"],43,[1,1,2,2])]:
        values=[]
        for verdict in ("faster","slower"):
            fixed=[v for v in q if v["outcome"]==verdict and v["destination"]=="B"]
            require(all(v["third"]==v["next_stable"] for v in fixed),"Mirrors return")
            values.extend((len(fixed),len({v["seed"] for v in fixed})))
        require(len(q)==n and values==expected,"Mirror sample",n)
    require([(r["seed"],r["first_stable"],r["next_stable"]) for r in fresh
             if r["blind"]=="1" and r["destination"]=="B" and r["outcome"]=="faster"]
             ==[("2151314","192","144")],"Preselected mirror")
    strata = list(table("seed"))
    require(len(strata)==18,"Segment count")
    for unit,target in [("events",[20971520,7130077,3621453,178282,31076,3585,235,12,0]),
                        ("boards",[524288,270301,248503,39317,11875,1976,176,10,0])]:
        require([sum(int(v[k]) for v in strata if v["unit"]==unit and int(v["start"])>=1200000)
                 for k in ("starts","solo","dry","changed","matched","some","all","budget","same")]
                ==target,unit)
    costs=[{k:int(n) for k,n in v.items()} for v in table("risk")]
    for r in costs:
        x,y=r["before"],r["after"]
        a,b,c,d=(r[k] for k in ("a0","b0","a1","b1"))
        require((r["pens"],r["dates"],r["each"])==
                ((c+d)*x <= (a+b)*y,r["new_days"]*x <= r["old_days"]*y,c*x<=a*y and d*x<=b*y),
                "Stroke rates",r["seed"])
    for criteria,items,unique in [((),235,176),(("pens",),12,10),(("pens","dates"),10,8),
                                  (("pens","dates","each"),1,1),(("pens","matching_both"),0,0)]:
        q=[r for r in costs if all(r[k] for k in criteria)]
        require((len(q),len({r["seed"] for r in q}))==(items,unique),"Costs",criteria)
    require([v["seed"] for v in costs if v["each"]]==[1389118],"Individual stroke rates")
    entries = list(table("trace"))
    for k,times in [("old",([10,2],[16,17,18,19])), ("new",([10,0],[]))]:
        arm=[r for r in entries if r["seed"]=="1389118" and r["path"]==k]
        require(len(arm)==120 and arm[0]["q5"]=="17" and
                ([sum(r[f]=="5" for r in arm) for f in ("nominal_a","nominal_b")],
                 [int(r["tick"]) for r in arm if r["remaining"]=="0"])==times,
                "120-tick trace",k)
    arms=[r for r in table("holder") if r["omit"]=="1"]
    require(len(arms)==16 and all((r["stable"]=="0")==(r["q4"]=="0") for r in arms)
            and all(r["code"]=="R" for r in table("holder")), "Side film")
    require(Counter((v["partner"],v["stable"]) for v in arms)==
            {("0","0"):4,("0","264"):4,("1","0"):4,("1","84"):4}, "Single swap")
    pivot={(r["path"],r["exchange"],int(r["tick"])):r for r in entries
           if r["seed"]=="937305"}
    for path in ("old","new"):
        for swap in ("0","1"):
            dry_side=(path=="new")!=(swap=="1")
            start=pivot[path,swap,0]
            turn=pivot[path,swap,4]
            end=pivot[path,swap,12]
            require((start["delay"],start["pose_a"],start["q5"])==("420","23","13") and
                    (start["q4"]=="0")==dry_side and int(turn["pose_a"])//4==1 and
                    int(turn["after_a"])//4==(2 if dry_side else 0) and
                    int(end["remaining"])==(24 if dry_side else 0), "Turn and return",path,swap)
    require(sum(v["paired"]==v["omit"]=="1" and v["stable"]=="0"
                for v in table("marks"))==8,"Single deletions")
    print("Central counts, trajectories, controls and denominators verified.")


if __name__=="__main__":
    check()
