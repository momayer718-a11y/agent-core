"""Independent replay. No imports from the source matcher, runner or observer."""

from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path
import csv
import json

ROOT = Path(__file__).resolve().parent
ABC = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqr"
MEANING = dict(zip(ABC, product((0,1),range(3),range(3),range(3)), strict=True))
GATES = {"A":"0011", "B":"0101", "and":"0001", "or":"0111"}
GRID = {"1":"0001", "3":"0011", "5":"0101", "7":"0111"}
POLICIES = ("full","partial","positive","negative","fixed","last","most")
SWITCH = str.maketrans("35","53")


def same(got, wanted, location):
    if got != wanted:
        raise ValueError(location, str(got)[:400], str(wanted)[:400])


def rows(name):
    with (ROOT/name).open(encoding="utf-8") as stream:
        yield from csv.DictReader(stream)


def winner(x, y):
    return "35" if x==y else "3" if x>y else "5"


def infer(tape):
    # Old data pin down both diagonal values. A single missing input can
    # constrain an off-diagonal only when the known value differs from y.
    prior = set()
    complete = set()
    positive = set("35")
    negative = set("35")
    danger = set()
    active = [[],[]]
    for n,ch in enumerate(tape,1):
        q,x,y,z = MEANING[ch]
        for j,value in enumerate((x,y)):
            if value==1:
                active[j].append(n)
            if value in (0,1) and value!=q:
                danger.add(q)
        if z==2 or (x,y)==(2,2):
            continue
        if x==2 or y==2:
            if z not in (x,y):
                prior.add((2*(z if x==2 else x)+(z if y==2 else y), str(z)))
        else:
            complete.add((2*x+y,str(z)))
            possible = positive if z else negative
            if x!=z:
                possible.discard("3")
            if y!=z:
                possible.discard("5")
    def allowed(facts):
        return "".join(k for k,g in GRID.items() if all(g[i]==v for i,v in facts)) or "-"
    def names(s):
        return "".join(sorted(s)) or "-"
    return [sum(2**q for q in danger),allowed(complete),allowed(complete|prior),
            names(positive),names(negative),names(positive & negative),
            winner(*(max(seq,default=0) for seq in active)),winner(*map(len,active))]


def geometry(word, family, h):
    # Independent one-lane recurrences. Replenishment enters before the
    # subsequent request. Derive both trailing signals by slicing the word.
    def supply(limit, period):
        stock = limit
        column = []
        for i,request in enumerate(word):
            if i and i%period==0:
                stock = min(limit,stock+1)
            used = int(request=="1" and stock>0)
            column.append(used)
            stock -= used
        return column
    p,d,width,need = (2,3,5,3) if h==10 else (3,4,7,4)
    first = supply(1,p)
    second = supply(2,d)
    for i,letter in enumerate(word):
        q = int(letter)
        m = int(word[:i].endswith("11"))
        n = int(word[max(0,i-width):i].count("1")>=need)
        if family=="tank":
            yield first[i], second[i]
        elif family=="tail":
            yield max(m,q), max(n,q)
        elif family in ("mixed","cross"):
            yield (first[i],second[i]) if q else (m,n) if family=="mixed" else (n,m)
        else:
            raise ValueError(family)


def minimal(table, x, y):
    if table=="N":
        return 0
    original = table[2*x+y]
    a = table[2*(1-x)+y]!=original
    b = table[2*x+(1-y)]!=original
    if a or b:
        return int(a)+2*int(b)
    return 4 if table[2*(1-x)+(1-y)]!=original else 0


def history(word, shape, mode, rule, swap):
    actual, faults = "", []
    split = 0
    reports = []
    for t,(q,(a,b)) in enumerate(zip(map(int,word),shape,strict=True),1):
        if mode=="sync":
            b = a
        if not split and a!=b:
            split = t
        z = int(GATES[rule][2*a+b])
        x,y = (b,a) if swap else (a,b)
        actual += str(4*x+2*y+z)
        faults.append(int(q!=z))
        if mode=="noise" and t%3==0:
            a = 1
        if mode=="missing" or mode=="alternate" and t%2 or mode=="reverse" and not t%2:
            b = 2
        if mode=="alternate" and not t%2 or mode=="reverse" and t%2:
            a = 2
        x,y = (b,a) if swap else (a,b)
        reports.append(ABC[27*q+9*x+3*y+z])
    horizon = len(word)
    main = "".join(reports)
    prefixes = [""]
    for n in range(1,horizon+1):
        log = main[:n]
        if mode=="late":
            # At the cut after n events one action on each of the last
            # two rows is pending. Only the newest result is also pending.
            items = list(log)
            for j in range(max(0,n-2),n):
                q,u,v,w = MEANING[items[j]]
                if j%2==swap:
                    u = 2
                else:
                    v = 2
                items[j] = ABC[27*q+9*u+3*v+(2 if j==n-1 else w)]
            log = "".join(items)
        prefixes.append(log)
    return actual, faults, split, prefixes


def receipt(lookup):
    keys = sorted(lookup)
    values = [lookup[key][0] for key in keys]
    return sha256(json.dumps([keys,values],separators=(",",":")).encode("ascii")).hexdigest()


def decision(log, cache):
    if log not in cache:
        row = infer(log)
        label = "".join("!" if item=="-" else item if len(item)==1 else "?" for item in row[1:])
        distinguishable = any((x,y) in [(1,0),(0,1)] and z!=2 for _,x,y,z in map(MEANING.get,log))
        cache[log] = row,label,distinguishable
    return cache[log]


FIELDS = ("runs ticks first_runs clean_runs old_wrong old_unanswered held saved cost kept left "
          "clean_cost correct wrong unresolved conflict local_correct lead_sum lead_positive "
          "ever first_wrong changed final_clean_answer clean_wrong").split()


def cutpoints(path):
    start = next((i for i,c in enumerate(path) if c in GRID),None)
    if start is None:
        return 0,0
    lost = next((i+1 for i in range(start+1,len(path)) if path[i]!=path[start]),0)
    return start+1,lost


class Audit:
    def __init__(self,h,prefix):
        self.h = h
        self.prefix = prefix
        self.metrics = defaultdict(lambda:[0]*len(FIELDS))
        self.reasons = Counter()
        self.alarms = Counter()
        self.guesses = Counter()
        self.truth = Counter()
        self.examples = {}
        self.old = iter(self.data("old"))
        self.rounds = iter(self.data("clocks"))
        self.seen = 0

    def data(self,kind):
        return rows(self.prefix+kind+str(self.h)+".csv")

    def one(self,key,row,word,shape,caches):
        f,m,g,s = key
        actual, errors, split, prefixes = history(word,shape,m,g,s)
        number = sum(errors)
        t = errors.index(1)+1 if number else 0
        gate = GATES[g]
        table = "N" if m=="shadow" else gate[0]+gate[2]+gate[1]+gate[3] if s else gate
        target = "N" if table=="N" else str(int(table,2))
        if t:
            a,b = divmod(int(actual[t-1])>>1,2)
            influence = minimal(table,a,b)
        else:
            influence = -1
        found = [decision(log,cache) for log,cache in zip(prefixes,caches,strict=True)]
        visible = next((j for j,d in enumerate(found,1) if d[2]),0)
        paths = list(map("".join,zip(*(d[1] for d in found),strict=True)))
        starts, changes = "", ""
        at = found[t-1][1] if t else "......."
        warnings = [bool(z[0][0] & (int(q)+1)) for q,z in zip(word,found[:-1],strict=True)]
        for policy,path,answer in zip(POLICIES,paths,at,strict=True):
            group = f,m,g,policy
            block = f,m,policy
            first,loss = cutpoints(path)
            starts += format(first,"x")
            changes += format(loss,"x")
            hit = answer==target
            miss = answer in GRID and not hit
            local = answer in GRID and minimal(GRID[answer],a,b)==influence
            lead = t-len(path[:t].rstrip(answer))-1 if hit else 0
            halted = [k for k,alert in enumerate(warnings) if alert and path[k] in GRID]
            saved = sum(errors[k] for k in halted)
            cost = len(halted)-saved
            last = not t and path[-1] in GRID
            increment = (1,self.h,t>0,t==0,number,0,len(halted),saved,cost,self.h-number-cost,
                         number-saved,0 if t else cost,hit,miss,answer=="?",answer=="!",local,
                         lead,lead>0,first>0,bool(first and path[first-1]!=target),loss>0,
                         last,last and path[-1]!=target)
            counts = self.metrics[group]
            for i,val in enumerate(increment):
                counts[i] += val
            if t:
                self.alarms[group+("saved_T" if t-1 in halted else "passed_T",)] += 1
                self.truth[block+(target,)] += 1
                if answer in GRID:
                    self.guesses[block+(answer,)] += 1
                if policy=="partial":
                    why = ("identified" if hit else "misidentified" if miss else
                           "inconsistent" if answer=="!" else "no_split_yet" if not 0<split<t else
                           "no_complete_split_yet" if not 0<visible<=t else "multiple")
                    self.reasons[(f,m,g,why)] += 1
            outcome = "correct" if hit else "wrong" if miss else answer
            sample = (*group,outcome)
            if sample not in self.examples:
                self.examples[sample] = tuple(map(str,(s,word,actual,t,first,loss,path,lead)))
        expected = (g,s,word,actual,split,visible,t,influence,starts,at,found[-1][1],
                    changes,paths[1],paths[2])
        same(tuple(row.values()),tuple(map(str,expected)),(key,word))
        self.seen += 1

    def batches(self,kinds,modes):
        words = [format(i,"0"+str(self.h)+"b") for i in range(1<<self.h)]
        for f in kinds:
            shapes = [tuple(geometry(word,f,self.h)) for word in words]
            prior = list(geometry("10000000"*2,f,self.h))
            same(prior,([(1,1)]+[(0,0)]*7)*2,f)
            for m in modes:
                stream = iter(self.data(f+"_"+m))
                for g,s in product(GATES,range(2)):
                    key = f,m,g,s
                    old = (f,m,g,str(s),"e0000000"*2,"01","170")
                    same(tuple(next(self.old).values()),old,key)
                    caches = [{} for _ in range(self.h+1)]
                    for word,shape in zip(words,shapes,strict=True):
                        self.one(key,next(stream),word,shape,caches)
                    for before,cache in enumerate(caches,1):
                        stamp = (f,m,g,s,before,len(words),len(cache),receipt(cache))
                        same(tuple(next(self.rounds).values()),tuple(map(str,stamp)),key)
                same(next(stream,None),None,(f,m))
        same(next(self.old,None),None,"extra training")
        same(next(self.rounds,None),None,"extra clocks")
        same(self.seen,len(kinds)*len(modes)*8*len(words),"denominator")

    def check(self):
        for name,table in (("alarm",self.alarms),("reasons",self.reasons)):
            saved = [tuple(x.values()) for x in self.data(name)]
            same(saved,[(*key,str(value)) for key,value in sorted(table.items())],name)
        samples = [tuple(x.values()) for x in self.data("examples")]
        same(samples,[(*key,*value) for key,value in sorted(self.examples.items())],"examples")
        merged = defaultdict(Counter)
        saved = iter(self.data("scores"))
        for key,m in sorted(self.metrics.items()):
            same(tuple(next(saved).values()),(*key,*map(str,m)),key)
            f,mode,g,p = key
            merged[f,mode,p].update(dict(zip(FIELDS,m,strict=True)))
        same(next(saved,None),None,"extra scores")
        comparison = iter(self.data("compare"))
        for block,c in sorted(merged.items()):
            f,mode,p = block
            mass = sum(self.guesses[block+(z,)]*self.truth[block+(z,)] for z in GRID)
            saved_t = sum(self.alarms[f,mode,g,p,"saved_T"] for g in GATES)
            values = (c["first_runs"],c["correct"]+c["wrong"],c["correct"],c["wrong"],
                      c["unresolved"],c["conflict"],mass,c["first_runs"],c["local_correct"],
                      saved_t,c["cost"],c["left"],c["clean_cost"])
            same(tuple(next(comparison).values()),(*block,*map(str,values)),block)
        same(next(comparison,None),None,"extra comparisons")
        return self.seen



def mirrored(name):
    source = iter(rows(name))
    count = 0
    for gate in GATES:
        normal = list()
        for _ in range(1<<(10 if name.endswith("10.csv") else 12)):
            normal.append(next(source))
        for x in normal:
            y = next(source)
            same((x["rule"],y["rule"],x["swap"],y["swap"]),(gate,gate,"0","1"),name)
            for k in ("word","split","visible","T","first_choices","loss_times"):
                same(x[k],y[k],(name,k))
            for k in ("partial_path","positive_path","at_T","last"):
                same(x[k].translate(SWITCH),y[k],(name,k))
            same(x["physical"].translate(str.maketrans("2345","4523")),y["physical"],name)
            same({"1":"2","2":"1"}.get(x["influence"],x["influence"]),y["influence"],name)
            count += 1
    same(next(source,None),None,name)
    return count


def twins(base, copy):
    count = 0
    for a,b in zip(rows(base),rows(copy),strict=True):
        b["influence"] = a["influence"]
        same(a,b,base)
        count += 1
    return count


def records():
    lines = ["stage,runs,ticks,observations,renamed_pairs,twin_pairs"]
    settings = ((10,"",("tank","tail"),("direct","shadow","sync")),
                (12,"",("tank","tail"),("direct","late","missing","alternate","reverse",
                                         "noise","sync","shadow")),
                (12,"mix_",("mixed","cross"),("direct","alternate","reverse")))
    for h,prefix,kinds,modes in settings:
        audit = Audit(h,prefix)
        audit.batches(kinds,modes)
        n = audit.check()
        pairs = matched = 0
        for f in kinds:
            for m in modes:
                pairs += mirrored(prefix+f+"_"+m+str(h)+".csv")
            if "shadow" in modes:
                matched += twins(f+"_direct"+str(h)+".csv",f+"_shadow"+str(h)+".csv")
        same(pairs*2,n,"missing swap")
        lines.append(f"{prefix}{h},{n},{n*h},{n*(h+1)},{pairs},{matched}")
        print("Independent records",lines[-1],flush=True)
    return "\n".join(lines)+"\n"


if __name__=="__main__":
    print(records(),end="")
