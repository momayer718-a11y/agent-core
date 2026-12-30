"""Re-score complete tapes. Nothing here is available when choosing an action."""

from collections import Counter,defaultdict
from csv import DictReader
from io import StringIO
from pathlib import Path

from runbook import ROUTES,rank,save
from tracks import DELAY,ELAPSED,compare,course,given,stats,turns

ROOT = Path(__file__).resolve().parent
COUNTS = ("runs joint any_harm other net net_up net_down net_flat net_up_harm transfer "
          "no_slower joint_no_slower slower faster held time_before time_after late_before late_after "
          "ab_only_harm ab_only_neutral").split()
SIDE = ("better neutral harmed total_before total_after worst_before worst_after "
        "late_before late_after slower faster held").split()
HISTORY = ("cases phases J H N reset_only local_only donor_only retained_only recovered "
           "lost finite_turn finite_joint closed cut cyclic_turn cyclic_joint "
           "joint_in_cycle max_period").split()
TESTS = ("one_strict","all_strict","one_net","all_net")


def listing(source):
    return DictReader(StringIO(source))


def split(tape):
    return tuple(tape[i:i+12] for i in range(0,len(tape),12))


def text_table(header,rows):
    return "".join(",".join(map(str,row))+"\n" for row in [tuple(header),*rows])


def table(counts,keys,fields):
    return text_table((*keys,*fields),[(*k,*(int(c[f]) for f in fields))
                                       for k,c in sorted(counts.items())])


def classify(old,new):
    status,net = compare(old,new)
    return "H" if "-" in status else "N" if "=" in status else "J"


def direction(now,wait):
    status,net = compare(now,wait)
    strict = "wait" if status=="++" else "go" if compare(wait,now)[0]=="++" else "tie"
    return strict,"wait" if net>0 else "go" if net<0 else "tie"


def opposing(row,local):
    toggle = split(row["toggle"])
    now,wait = (toggle,local) if DELAY[local[0][0]] else (local,toggle)
    short = direction(tuple(x[:1] for x in now),tuple(x[:1] for x in wait))
    whole = direction(now,wait)
    return short[0],whole[0],short[1],whole[1]


class Log:
    def __init__(self):
        self.totals = defaultdict(Counter)
        self.actors = defaultdict(Counter)
        self.shifts = defaultdict(Counter)
        self.forks = Counter()
        self.strata = defaultdict(Counter)
        self.examples = {}
        self.decisions = {}
        self.encounters = Counter()
        self.views = defaultdict(dict)

    def score(self,cost,scene,names,kind,old,new):
        key = cost,scene,kind
        c = self.totals[key]
        status,net = compare(old,new)
        if cost==0 and kind not in ("over_reset","over_donor") and net>0:
            raise ValueError("work-conserving lower bound")
        j = status=="+"*len(names)
        h = "-" in status
        c["runs"] += 1
        c["joint"] += j
        c["any_harm"] += h
        c["other"] += not (j or h)
        c["net"] += net
        c["net_up" if net>0 else "net_down" if net<0 else "net_flat"] += 1
        c["net_up_harm"] += net>0 and h
        c["transfer"] += net==0 and h
        c["ab_only_harm"] += status=="++-"
        c["ab_only_neutral"] += status=="++="
        slower = 0
        for who,sign,b,a in zip(names,status,old,new,strict=True):
            party = self.actors[key+(who,)]
            party[{"+":"better","-":"harmed","=":"neutral"}[sign]] += 1
            for part,tape in (("before",b),("after",a)):
                m = stats(tape)
                for k in ("total","worst","late"):
                    party[k+"_"+part] += m[k]
                c["time_"+part] += m["total"]
                c["late_"+part] += m["late"]
            bad = good = waited = 0
            for x,y in zip(b,a,strict=True):
                bad += ELAPSED[x]<ELAPSED[y]
                good += ELAPSED[x]>ELAPSED[y]
                waited += DELAY[y]
            for k,value in (("slower",bad),("faster",good),("held",waited)):
                party[k] += value
                c[k] += value
            slower += bad
        c["no_slower"] += not slower
        c["joint_no_slower"] += j and not slower
        return status,net

    def middle(self,cost,route,r,warm,zero):
        a,b,c,order = (r[k] for k in ("a","b","c","order"))
        direct,own,fixed,fresh,donor = (split(r[k]) for k in ("base","local","fixed","reset","donor"))
        status,net = self.score(cost,route,route,"local",direct,own)
        for tag,x in (("fixed",fixed),("reset",fresh),("donor",donor)):
            self.score(cost,route,route,tag,direct,x)
        for tag,x in (("over_reset",fresh),("over_donor",donor)):
            self.score(cost,route,route,tag,x,own)
        new = dict(zip(route,own,strict=True))
        base = dict(zip(route,direct,strict=True))
        for name in "ABC":
            if name not in new:
                new[name] = r["departed"]
                base[name] = "1"*12
        x = dict(zip("ABC",(*warm,"1"*12),strict=True))
        y = dict(zip("ABC",(*zero,"1"*12),strict=True))
        for kind,names in (("full_active",route),("full_everyone","ABC")):
            self.score(cost,route,names,kind,tuple(y[k]+base[k] for k in names),
                       tuple(x[k]+new[k] for k in names))
        key = cost,route
        q = self.shifts[key]
        q["cases"] += 1
        q["phases"] += len(r["phases"])
        q.update(r["phases"])
        j = status=="+"*len(route)
        h = "-" in status
        if (r["phases"][0]=="J")!=j:
            raise ValueError("identity shift")
        for fork,sample,lose,win in (("reset",fresh,"reset_only","local_only"),
                                     ("donor",donor,"donor_only","retained_only")):
            alternative = classify(direct,sample)
            q[lose] += not j and alternative=="J"
            q[win] += j and alternative!="J"
            if fork=="reset":
                q["recovered"] += not h and alternative=="H"
                q["lost"] += h and alternative!="H"
        for field in ("first_wait","first_effect","reset_fork","donor_fork"):
            self.forks[key+(field,int(r[field]))] += 1
        self.strata[key+(status,)]["runs"] += 1
        self.strata[key+(status,)]["net"] += net
        def sample(tag):
            self.examples.setdefault((*key,tag),(a,b,c,order,status,net,r["base"],r["local"]))
        if status=="++-":
            sample("third_pays")
        if net==0 and h:
            sample("flat_harm")
        if net>0 and h:
            sample("lower_harm")
        if j:
            sample("joint")
        if j and classify(direct,fresh)!="J":
            sample("needs_history")
        if not j and classify(direct,fresh)=="J":
            sample("reset_wins")
        if len(route)==2:
            alternating = turns(own,False)
            q["finite_turn"] += alternating
            q["finite_joint"] += alternating and j
            if r["cycle"]=="cut":
                q["cut"] += 1
            else:
                start,n,rot,outcome,average = r["cycle"].split(".")
                q["closed"] += 1
                q["max_period"] = max(q["max_period"],int(n))
                q["cyclic_turn"] += int(rot)
                q["joint_in_cycle"] += outcome=="++"
                q["cyclic_joint"] += rot=="1" and outcome=="++"
                if rot=="1":
                    sample("turn_win" if outcome=="++" else "turn_not_win")
        if route=="AC":
            for test,answer in zip(TESTS,opposing(r,own),strict=True):
                self.encounters[cost,test,answer] += 1
                self.views[cost,test,a,b,order].setdefault(answer,c)

    def records(self,tag):
        paired = defaultdict(Counter)
        examples = {}
        for (cost,test,a,b,order),seen in self.views.items():
            k = cost,test
            paired[k]["groups"] += 1
            if "go" in seen and "wait" in seen:
                paired[k]["opposite"] += 1
                examples.setdefault(k,(a,b,order,seen["go"],seen["wait"]))
        for key,c in paired.items():
            for z in ("go","wait","tie"):
                c[z] = self.encounters[key+(z,)]
        tables = {
            "totals":table(self.totals,("cost","route","arm"),COUNTS),
            "sides":table(self.actors,("cost","route","arm","party"),SIDE),
            "history":table(self.shifts,("cost","route"),HISTORY),
            "strata":table(self.strata,("cost","route","verdict"),("runs","net")),
            "forks":text_table(("cost","route","kind","first","cases"),
                               [(*k,v) for k,v in sorted(self.forks.items())]),
            "opposite":text_table(("cost","test","groups","opposite","go","wait","tie",
                                   "a","b","order","c_go","c_wait"),
                                  [(*k,c["groups"],c["opposite"],c["go"],c["wait"],c["tie"],
                                    *examples.get(k,("-",)*5)) for k,c in sorted(paired.items())]),
            "examples":text_table(("cost","route","kind","a","b","c","order","status","net",
                                   "base","local"),[(*k,*v) for k,v in sorted(self.examples.items())])
        }
        return {tag+"_"+k+".csv":v for k,v in tables.items()}


def records(tag,raw=None):
    def read(name):
        return (ROOT/name).read_text(encoding="utf-8") if raw is None else raw[name]
    log = Log()
    for cost in (0,2):
        initial = {}
        for r in listing(read(f"{tag}_warm_{cost}.csv")):
            key = r["a"],r["b"],r["front"]
            t = course(key[:2],rank("AB",key[2]),cost)
            base = given(t,((0,)*12,)*2)
            data = split(r["warm"])
            log.score(cost,"AB","AB","training",base,data)
            initial[key] = data,base
        for scene in ROUTES:
            for r in listing(read(f"{tag}_{scene}_{cost}.csv")):
                order = r["order"]
                seen = "AB" if order.index("A")<order.index("B") else "BA"
                log.middle(cost,scene,r,*initial[r["a"],r["b"],seen])
    return log.records(tag)


if __name__=="__main__":
    save(records("one_dev"))
