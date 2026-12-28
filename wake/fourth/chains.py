"""从每个 A 沿真实 D 走三步。分开各线门槛、随机误伤和至少连续两次的两个窗口。"""
from support import check, load, lines, HERE, WAKE


def outputs(board):
    """09 逐行算开关，含反接。未接端输出零，位 i 是第 i 行。"""
    ports = set("AEGHNORTX")-set(board["missing"])
    ans = {p:0 for p in ports}
    for i in range(64):
        known = dict(zip("01abcdef", (0,1,*(int(x) for x in f"{i:06b}"))))
        while not ports.issubset(known):
            n = len(known)
            for k in ports-known.keys():
                src = board["wires"].get(k,"")
                if not src:
                    known[k] = 0
                elif set(src)<=known.keys():
                    x,y,*_ = [known[t] ^ (board["fault"]==[k,j]) for j,t in enumerate(src)]+[0]
                    known[k] = dict(A=x*y,E=int(x==y),G=x*(1-y),H=int(x<=y),N=1-x*y,
                                    O=max(x,y),R=int(x+y==0),T=1-x,X=int(x!=y))[k]
            check(len(known)>n,"cyclic input")
        for k in ports:
            ans[k] += known[k] << i
    return ans


def enough(w,hidden):
    return sum(sum(bool((w>>i ^ w>>(i+bit))&1) for i in hidden if i&bit==0 and i+bit in hidden)>=3
               for bit in [1,2,4,8,16,32])>=2


def panels():
    lab = WAKE/"lab09"/"fourth"
    cal = load(lab/"calibration.json")["seeds"]
    rows = []
    locks = [None]+[load(lab/f"lock{i}.json") for i in range(1,5)]
    for n,(r,m) in enumerate(zip(lines(lab/"seats.jsonl"),lines(lab/"moves.jsonl"),strict=True),1):
        s,g,a = str(r["seed"]),r["stage"],r["arm"]
        check(n==m["slot"]==r["slot"] and m["calls"][0]==["open"],"panel order")
        cfg = cal[s]
        block = cfg["batches"][g]
        hidden = set(range(64)).difference(*(b["rows"] for b in cfg["batches"]))
        check(sorted(hidden)==cfg["unseen"],"held out")
        start = r["start"]
        prior = outputs(start)
        old, parent = None,None
        if g:
            lock = locks[g][s]
            parent = lock["parent"]
            old = rows[parent-1]["last"]
            check(old==lock["word"] and start==lock["arms"][a]["board"],"old panel")
        wires = start["wires"].copy()
        blank = {}
        trials = []
        for (op,t,*edits),expected in zip(m["calls"][1:],r["trials"],strict=True):
            for cmd in edits:
                for board in (wires,blank):
                    if cmd[1:]=="-":
                        board.pop(cmd[0],None)
                    else:
                        board[cmd[0]]=cmd[1:]
            z = outputs(dict(start,wires=wires))[t]
            naked = outputs(dict(start,wires=blank))[t]
            hits = sum((z>>i)&1==int(key) for i,key in zip(block["rows"],block["goal"],strict=True))
            check((f"{z:016x}",hits,op,t)==tuple(expected[k] for k in ("word","hits","kind","tap")),
                  "panel projection")
            trials.append(dict(word=f"{z:016x}",hits=hits,valid=hits>=5 and enough(z,hidden),
                               new=z not in prior.values(),clear_same=z==naked))
        last=trials[-1]
        check(r["seal"]==dict(start,wires=wires),"final panel")
        rows.append(dict(slot=n,seed=int(s),stage=g,arm=a,parent=parent,old=old,last=last["word"],
                         lost=g>0 and int(old,16) not in prior.values(),
                         other_port=any(enough(z,hidden) for z in prior.values()),
                         first=trials[0],final=last))
    return rows


def assess(line,old,d,sham):
    """S 用与 D 相同的失能门槛，是否为同一物件另见各分项。"""
    if line=="07":
        return bool(d["cut"]),d["broken"],d["repair"],sham["broken"]
    if line=="08":
        return bool(d["cut"]),d["broken"],d["repair"],sham["broken"]
    if line=="09":
        valid = old["final"]["valid"]
        return valid,valid and d["lost"],d["lost"] and d["final"]["valid"] and d["last"]==old["last"],sham["lost"]
    if line=="10":
        qualified = old["end"]["usable"] and bool(old["used_new"])
        return qualified,qualified and not d["start"]["usable"],d["repair"],not sham["start"]["usable"]
    if line=="11":
        return d["pre"]==6,d["broken"],d["repair"],sham["pre"]==6 and sham["start"]<6
    check(line=="E3","line")
    return bool(d["cut"]),d["broken"],d["repair"],len(sham["pre"])>=2>len(sham["start"])


def summarize(name,rows):
    idx = {(r["seed"],r["stage"],r["arm"]):r for r in rows}
    seeds = sorted({r["seed"] for r in rows})
    check(len(idx)==len(rows)==13*len(seeds) and sorted(r["slot"] for r in rows)==list(range(1,len(rows)+1)),
          name+" roster")
    results = []
    for s in seeds:
        a=idx[s,0,"A"]
        seq=[]
        for g in range(1,4):
            keep,sham,d=(idx[s,g,arm] for arm in "ISD")
            check(all(r.get("parent",a["slot"])==a["slot"] for r in (keep,sham,d)),"parent")
            aim,lost,repair,accident=assess(name,a,d,sham)
            check(not lost or aim,"lost without aim")
            check(not repair or lost,"repair without loss")
            seq.append(dict(parent=a["slot"],I=keep["slot"],S=sham["slot"],D=d["slot"],
                            target=aim,loss=lost,restore=repair,sham_loss=accident))
            a=d
        final={arm:idx[s,4,arm]["slot"] for arm in "FZW"}
        tracks={k:"".join(str(int(r[k])) for r in seq) for k in ("target","loss","restore","sham_loss")}
        results.append(dict(seed=s,stages=seq,final=final,**tracks))
    stats={}
    for k in ("target","loss","restore","sham_loss"):
        t=[r[k] for r in results]
        stats[k]=dict(n=sum(x.count("1") for x in t),first=sum(x[0]=="1" for x in t),
                      first_two=sum(x[:2]=="11" for x in t),last_two=sum(x[1:]=="11" for x in t),
                      all_three=t.count("111"))
    return dict(lineages=results,summary=stats)


def main(engineering):
    routes = load(HERE/"routes.json")
    circuits = panels()
    inputs = {"07":routes["07"]["rows"],"08":load(HERE/"prices.json")["main"],
              "09":circuits,"10":load(HERE/"support.json")["rows"],"11":routes["11"]["rows"]}
    if engineering:
        inputs["E3"]=load(HERE/"paper.json")["rows"]
    groups = {k:summarize(k,rows) for k,rows in inputs.items()}
    return dict(groups=groups,panels=circuits)


if __name__=="__main__":
    eng=(HERE/"paper.json").is_file()
    expected=load(HERE/"chains.json")
    if not eng:
        expected["groups"].pop("E3")
    actual=main(eng)
    check(actual==expected,"continuity")
    print("OK chains",{k:v["summary"]["restore"]["all_three"] for k,v in actual["groups"].items()})
