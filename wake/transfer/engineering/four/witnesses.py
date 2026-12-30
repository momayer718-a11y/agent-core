"""Play each finite graph's first successful word through the frozen observer."""

from pathlib import Path
import csv

from devices import Pair, SPARSE, combine
from reader import train, advise
from transfer import view

ROOT = Path(__file__).resolve().parent


def actions(row,word):
    tank = Pair("tank",(int(row["p"]),int(row["d"])))
    tail = Pair("tail",(int(row["w"]),int(row["k"])))
    for t,z in enumerate(word,1):
        q = int(z)
        normal = tank.tick(t,q)
        drift = tail.tick(t,q)
        a,b = normal if q else drift if row["wiring"]=="mixed" else drift[::-1]
        yield q,a,b,combine(row["rule"],a,b)


def records():
    lines = [("p","d","w","k","wiring","condition","rule","word","physical","row_01",
              "row_10","first_before","T","lead","partial_before_T_inclusive","visible_at_T")]
    with (ROOT/"reach.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            word = row["shortest"]
            if word=="-":
                continue
            obs = row["condition"]
            model = train(view(list(actions(row,SPARSE)),len(SPARSE)+1,0,"direct"))
            old = model[0]
            trace = []
            physical = ""
            path = ""
            found = {}
            for t,(q,a,b,y) in enumerate(actions(row,word),1):
                log = view(trace,t,0,obs)
                chosen = advise(log,*model)[2]
                if chosen=="-" or (y!=old[q])!=(t==len(word)):
                    raise ValueError("bad first error or contradiction")
                path += chosen if len(chosen)==1 else "?"
                physical += str(4*a+2*b+y)
                trace.append((q,a,b,y))
                if t<len(word) and a!=b:
                    sees_left = (t%2==1)==(obs=="alternate")
                    if obs=="direct" or (a if sees_left else b)!=y:
                        found.setdefault(2*a+b,t)
            wanted = {"A":"3","B":"5","and":"1","or":"7"}[row["rule"]]
            first = max(found[1],found[2])+1
            if path!="?"*(first-1)+wanted*(len(word)-first+1):
                raise ValueError("identification time disagrees")
            lines.append((*list(row.values())[:7],word,physical,found[1],found[2],first,
                          len(word),len(word)-first,path,log))
    return "".join(",".join(map(str,line))+"\n" for line in lines)


if __name__=="__main__":
    data = records()
    with (ROOT/"witnesses.csv").open("x",encoding="utf-8") as f:
        f.write(data)
