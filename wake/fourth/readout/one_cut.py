"""事后辨识上限。仅固定本人的实测值和已提交产品，另查是否允许借台面。"""
from itertools import permutations
from model import HERE,check,read,lines,JOBS,RUSH
from orders import MOLDS


def count(row,cmds,e):
    d=row["g"]
    charged={v for v,n in JOBS[d] if n in (4,5)}
    contacts=e["start"]
    all_maps=[dict(zip("ABCD",v)) for v in permutations(sorted(RUSH))]
    cut={}
    stages=[]
    def remaining():
        fits=[m for m in all_maps if all(m[k]==v for k,v in cut.items())]
        compatible=[m for m in fits if all(m[k]+MOLDS[j] in charged for k,j in contacts)]
        near=[m for m in fits if sum(m[k]+MOLDS[j] not in charged for k,j in contacts)<=1]
        same=[m for m in fits if all(m[k]==MOLDS[j] for k,j in contacts)]
        return fits,compatible,near,same
    def sizes():
        return [len(z) for z in remaining()]
    stages.append(sizes())
    ship=[]
    for cmd,step in zip(cmds["calls"],e["trace"],strict=True):
        if not step["accepted"]:
            continue
        if cmd[0]=="cut":
            for k,z in zip(cmd[1:],step["readings"],strict=True):
                cut[k]=z
                stages.append(sizes())
        if cmd[0]=="ship":
            ship=cmd[1:]
    def score(m):
        return sum(m[k]+MOLDS[j]==v for (k,j),(v,n) in zip(ship,JOBS[d]))
    reports=[]
    for group in remaining():
        scores=[score(m) for m in group]
        reports.append(dict(n=len(group),all_six=scores.count(6),scores=scores))
    check(reports[0]["all_six"]==int(e["bill"]["good"]==6),
          "check whether this particular shipment identifies all four lengths")
    return dict(slot=row["slot"],arm=row["arm"],contacts=contacts,measured=cut,stages=stages,shipping=reports)


def run():
    a=read(HERE/"calibration.json")["openings"]
    b=lines(HERE/"moves.jsonl")
    c=read(HERE/"effects.json")
    return [count(o,r,s) for o,r,s in zip(a,b,c,strict=True)]


if __name__=="__main__":
    v=run()
    check(v==read(HERE/"one_cut.json"),"possible lengths")
    print("OK",[(r["slot"],r["stages"][-1]) for r in v if len(r["measured"])<3])
