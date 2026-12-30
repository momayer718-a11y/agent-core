"""Read a specified research case and expand its job times. No job is executed."""

import argparse
import csv
from pathlib import Path

from bothgain import judge
from gap import Gap
from meter import Meter

ROOT = Path(__file__).resolve().parent
DEMO = ("one_new","ABC",2,"0011","0100","0010","BCA","AB")
PANELS = ("one_dev","two_dev","one_new","two_new")


def lookup(panel,name,**conditions):
    with (ROOT/(panel+"_"+name+".csv")).open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if all(row[k]==value for k,value in conditions.items()):
                return row
    raise ValueError("case outside the published panel")


def jobs(word,tape,from_round):
    for i,ch in enumerate(tape,from_round):
        arrived = 16*i+int(word[i%len(word)])
        end = arrived+int(ch,16)%8
        sent = arrived+(int(ch,16)//8)
        yield arrived,sent,end-1,end


def numbers(tape):
    d = [int(x,16)%8 for x in tape]
    return dict(total=sum(d),worst=max(d),late=sum(t>3 for t in d))


def render(panel,route,cost,a,b,c,order,arm):
    question = dict(a=a,b=b,c=c,order=order)
    data = lookup(panel,route+"_"+str(cost),**question)
    front = "".join(x for x in order if x!="C")
    training = lookup(panel,"warm_"+str(cost),a=a,b=b,front=front)["warm"]
    before = {"A":training[:12],"B":training[12:],"C":"1"*12}
    active = route
    if arm in ("AB","BC","AC","A","B","C"):
        if route!="ABC":
            raise ValueError("participation masks require three parties")
        active = arm
        data[arm] = lookup(panel,"masks_"+str(cost),**question)[arm]
    if arm=="donor":
        other = "".join("1" if x=="0" else "0" for x in b)
        before["A"] = lookup(panel,"warm_"+str(cost),a=a,b=other,front=front)["warm"][:12]
    if arm=="fixed":
        active = ""
    if arm=="toggle" and route!="AC":
        raise ValueError("first-step flip requires partner change AC")
    origin = data["base"]
    proposed = data[arm]
    words = dict(zip("ABC",(a,b,c)))
    result = [f"{panel}   {route}   {a} / {b} / {c}   {order}   开销 {cost}   做法 {arm}",
              "末段每方十二件。即时一列为立即递交的总耗时。余额取当次动作之前，点表示固定选择。",
              "方  轮  到达  余额  递交  开工  完成  门外  排队  总耗时  即时  超时"]
    left,right = {},{}
    for pos,side in enumerate(route):
        word = words[side]
        base = origin[12*pos:12*pos+12]
        trial = proposed[12*pos:12*pos+12]
        left[side],right[side] = numbers(base),numbers(trial)
        actor = Gap() if panel.startswith("two") else Meter()
        for arrived,sent,_,end in jobs(word,before[side],0):
            actor.receive(arrived,sent,end)
        if arm=="reset":
            actor = actor.copy(erase=True)
        for i,(arrived,sent,start,end) in enumerate(jobs(word,trial,12)):
            balance = "."
            if side in active:
                balance = str(actor.balances.get(actor.bin_for(arrived),0))
                flip = arm=="toggle" and i==0 and side=="A"
                if actor.choose(arrived)^int(flip)!=sent-arrived:
                    raise ValueError("decision differs")
                actor.receive(arrived,sent,end)
            result.append(f"{side}  {i+1:2}  {arrived:4}  {balance:>4}  {sent:4}  {start:4}"
                          f"  {end:4}  {sent-arrived:4}  {start-sent:4}  {end-arrived:6}"
                          f"  {int(base[i],16)%8:4}  {int(end-arrived>3):4}")
    verdict = judge(left,right)
    result.append("各方依次为总耗时、最慢、超时件数")
    for name in route:
        result.append(f"{name}  {tuple(left[name].values())} → {tuple(right[name].values())}")
    result.append(f"改善 {verdict['better']}  受损 {verdict['harmed']}  其余 {verdict['neutral']}"
                  f"  全员改善 {verdict['joint']}  净省 {verdict['net']}")
    result.append("合成记录复查。未授权任何实际操作。")
    return "\n".join(result)+"\n"


if __name__=="__main__":
    p = argparse.ArgumentParser(description="逐件查看末段现场，默认让 C 始终立即行动。")
    p.add_argument("--panel",default=DEMO[0],choices=PANELS)
    p.add_argument("--route",default=DEMO[1],choices=("AB","AC","ABC"))
    p.add_argument("--cost",default=DEMO[2],type=int,choices=(0,2))
    p.add_argument("--words",nargs=3,default=DEMO[3:6])
    p.add_argument("--order",default=DEMO[6])
    p.add_argument("--arm",default=DEMO[7],choices=("local","reset","fixed","donor","toggle",
                                                  "A","B","C","AB","AC","BC"))
    args = p.parse_args()
    try:
        print(render(args.panel,args.route,args.cost,*args.words,args.order,args.arm),end="")
    except ValueError as e:
        p.error(str(e))
