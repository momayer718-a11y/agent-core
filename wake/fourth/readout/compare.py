"""把实访与程序替换分列，核对交互页的静态投影和全部三十二种可达计数。"""
import json
from pathlib import Path
from itertools import product
from copy import deepcopy
from model import M, LAB, costs, openings, pairs, read, lines

HERE=Path(__file__).resolve().parent


def require(test,what):
    if not test:
        raise ValueError(what)


def project():
    old=json.loads((HERE.parent/"past.json").read_text(encoding="utf-8"))
    choices=json.loads((HERE.parent/"choice.json").read_text(encoding="utf-8"))
    parts=[]
    for v,g in zip(old["cases"],choices["groups"],strict=True):
        require(v["original"]==g["removed"] and v["origin"]==g["origin"],"order")
        locked,=g["cases"]["D"]["inputs"]
        original=v["original"]
        item=g["cases"]["D"]["tested"][original]
        parts.append(dict(seed=v["seed"],g=v["stage"],b=v["origin"],goal=item["goal"],
                          hold=locked,keep=v["real_before"][locked[0]],at=v["real_before"][original[0]],
                          prim=original,alt=v["alternate"],ok=v["same_after"],removed=v["then_removed"],
                          D=v["D"],Z=v["Z"],slotD=g["cases"]["D"]["slot"],slotZ=g["cases"]["Z"]["slot"],
                          index=v["index"]))
    options=[]
    for flags in product(*([(0,1) if p["ok"] else (0,) for p in parts])):
        chosen=[p["alt" if b else "prim"] for b,p in zip(flags,parts,strict=True)]
        hits=[sum(c==p[group] for c,p in zip(chosen,parts,strict=True)) for group in "DZ"]
        options.append(("".join(str(b) for b in flags),*hits))
    require(options==[(row["changes"],row["D"],row["Z"]) for row in old["fixed_witnesses"]],"cases")
    require(len(options)==32 and len(parts)==8,"count")
    return parts



def simulate(world,cmds,seed,g,upstream=False):
    st=M.begin(deepcopy(world))
    path=[deepcopy(st)]
    for cmd in cmds:
        require(M.apply(st,cmd),"illegal actual or substituted command")
        path.append(deepcopy(st))
    require(st["sealed"] and st["status"]=="shipped" and not st["errors"],"end")
    bill=costs(st,seed,g)
    if upstream:
        # B 和新访客的急件顺序不同。按上游原顺序重算，核对其完整账单。
        hits=sum(M.mapping(seed)[k]==v for k,v in zip(st["rush"],M.ORDERS[g][1],strict=True))
        bill["total"]+=12*(bill["rush_hits"]-hits)
        bill.update(rush_hits=hits,rush_fee=12*(4-hits))
    require(bill["good"]==6 and bill["travel"]==0,"charged products")
    return path,bill


def checks():
    records=read(HERE/"sources.json")["cases"]
    up=lines(LAB/"free"/"states.jsonl")
    down=lines(HERE/"moves.jsonl")
    book=openings()
    cases=read(HERE.parent/"past.json")["cases"]
    same={"D":0,"Z":0}
    for source,pair in zip(records,cases,strict=True):
        o=source["opening"]
        s,g=o["seed"],o["g"]
        raw=source["move"]["calls"]
        alt=raw[:-2]+[pair["alternative_calls"][k] for k in ("put","ship")]
        (pr,br),(pa,ba)=[simulate(o["world"],seq,s,g,True) for seq in (raw,alt)]
        observed=up[o["slot"]-1]
        require(br["total"]==observed["total"] and br["rush_hits"]==observed["hit"],"real B cost")
        require(pr[:-2]==pa[:-2] and br["total"]==ba["total"] and br["moves"]==ba["moves"]==4,"B cost")
        real,swap=pr[-1]["world"],pa[-1]["world"]
        require(real==source["world"] and swap["pos"]==pair["alternative_before"],"B terminal states")
        for arm in "HDZ":
            entry,=[r for r in book if r["arm"]==arm and (r["seed"],r["g"])==(s,g)]
            n=entry["slot"]
            actual=simulate(entry["world"],down[n-1]["calls"],s,g)
            if arm=="H":
                require(entry["world"]==real and real!=swap,"visible H")
                continue
            other=deepcopy(swap)
            removed=pairs(other)[entry["index"]] if arm=="D" else M.TOOLS
            for t in removed:
                other["pos"][t]="x"
            require((other==entry["world"])==(arm=="Z" or pair["same_after"]),"D or Z")
            if other==entry["world"]:
                require(actual==simulate(other,down[n-1]["calls"],s,g),"trace and cost")
                same[arm]+=1
    require(same=={"D":5,"Z":8},"matching substitutions")


if __name__=="__main__":
    checks()
    html=(HERE.parent/"change_past.html").read_text(encoding="utf-8")
    prefix='<script type="application/json" id="cases">'
    require(html.count(prefix)==1,"one data block")
    require(json.loads(html.split(prefix)[1].split("</script>")[0])==project(),"case data")
    print("OK eight sources, 32 histories")
