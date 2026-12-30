"""Independent audit from the published cell codes. No runner or policy imports."""

from collections import Counter,defaultdict,deque
import csv
from functools import lru_cache
from itertools import permutations,product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HELD = {x:int(x,16)>7 for x in "0123456789abcdef"}
TIME = {x:int(x,16)%8 for x in HELD}
MASKS = ("none","A","B","C","AB","AC","BC","ABC")


def match(actual,wanted,key):
    if actual!=wanted:
        raise ValueError(key,str(actual)[:200],str(wanted)[:200])


def source(tag,table):
    with (ROOT/(tag+"_"+table+".csv")).open(encoding="utf-8") as f:
        yield from csv.DictReader(f)


def read(s):
    if len(s)%12:
        raise ValueError("incomplete record")
    return tuple(s[i:i+12] for i in range(0,len(s),12))


def physical(cost,priority,arrival,choices):
    # Explicit clock. An unfinished setup or a one-tick job consumes one cell.
    todo = deque()
    ordinal = {name:i for i,name in enumerate(sorted(priority))}
    times = [None]*len(choices)
    for t in range(7):
        batch = [ordinal[k] for k in priority if arrival[ordinal[k]]+choices[ordinal[k]]==t]
        if len(batch)>1:
            todo.extend([None]*cost)
        todo.extend(batch)
        if todo:
            job = todo.popleft()
            if job is not None:
                times[job] = t+1-arrival[job]
                if times[job]<=choices[job]:
                    raise ValueError("bad duration")
    if todo or None in times:
        raise ValueError("unfinished work")
    return tuple(times)


physical = lru_cache(maxsize=1024)(physical)


def surfaces(cost,priority,words):
    presets = tuple(product((0,1),repeat=len(priority)))
    return tuple({a:physical(cost,priority,tuple(map(int,bits)),a) for a in presets}
                 for bits in zip(*words,strict=True))


surfaces = lru_cache(maxsize=8192)(surfaces)


def decode(tapes):
    columns = list(zip(*tapes,strict=True))
    return tuple(tuple(HELD[x] for x in col) for col in columns)


def resubmit(surface,choices):
    return tuple(surface[i%len(surface)][event] for i,event in enumerate(choices))


def cleared(tapes,lines):
    for row,observed in zip(zip(*tapes,strict=True),lines,strict=True):
        if tuple(map(TIME.get,row))!=observed:
            raise ValueError("wrong duration at a clock tick")


def triple(seq):
    return sum(seq),max(seq),sum(v>=4 for v in seq)


def result(lines):
    return tuple(map(triple,zip(*lines,strict=True)))


def grade(before,after):
    result = ""
    for x,y in zip(before,after,strict=True):
        if all(a>=b for a,b in zip(x,y)):
            result += "+" if x[0]!=y[0] else "="
        else:
            result += "-"
    net = sum(x[0] for x in before)-sum(x[0] for x in after)
    return result,net


def tag_for(v):
    if all(z=="+" for z in v):
        return "J"
    return "N" if "-" not in v else "H"


def check_phases(cost,priority,words,events):
    site = surfaces(cost,priority,words)
    first = result(resubmit(site,((0,)*len(words),)*12))
    answer = ""
    for offset in range(12):
        this = result(resubmit(site,events[offset:]+events[:offset]))
        sign,net = grade(first,this)
        if cost==0 and net>0:
            raise ValueError("violated the no-setup bound")
        answer += tag_for(sign)
    return answer


check_phases = lru_cache(maxsize=32768)(check_phases)


def rotating(sequence,closed):
    if (True,True) in sequence:
        return False
    events = [a for a,b in sequence if a!=b]
    if len(events)<2 or closed and len(events)%2:
        return False
    return all(v==(events[0]^(i%2)) for i,v in enumerate(events))


def bins(word,split):
    if not split:
        return (0,)*len(word)
    return tuple(1+int(bit)-int(word[i-1]) for i,bit in enumerate(word))


def limit_cycle(cost,priority,words,split,seed):
    table = surfaces(cost,priority,words)
    indices = list(zip(*(bins(word,split) for word in words)))
    # The first-job account can never be addressed again. Offsets repeat
    # at word boundaries, so we only retain the three active balances.
    count = [list(z[:3]) for z in seed]
    visited = {}
    events = []
    p = len(table)
    for block in range(257):
        sig = tuple(count[0]+count[1])
        if sig in visited:
            i = visited[sig]
            repeating = events[i*p:]
            old = result(resubmit(table,[(0,0)]*len(repeating)))
            new = result(resubmit(table,repeating))
            signs,net = grade(old,new)
            return f"{i}.{block-i}.{int(rotating(repeating,True))}.{signs}.{net}"
        if block==256:
            return "cut"
        visited[sig] = block
        for floor,positions in zip(table,indices,strict=True):
            current = [count[k][q] for k,q in enumerate(positions)]
            wait = tuple(int(z>=5) for z in current)
            events.append(wait)
            for k,(q,d) in enumerate(zip(positions,floor[wait],strict=True)):
                count[k][q] = current[k]%5 + d-1-wait[k]
                if not 0<=count[k][q]<=8:
                    raise ValueError("unbounded natural balance")
    raise ValueError("missing boundary")


limit_cycle = lru_cache(maxsize=32768)(limit_cycle)

def unit_stats(tapes):
    return tuple(triple([TIME[z] for z in x]) for x in tapes)


unit_stats = lru_cache(maxsize=32768)(unit_stats)


def difftime(left,right,mapping):
    first = 13
    for a,b in zip(left,right,strict=True):
        for i,(x,y) in enumerate(zip(a,b,strict=True),1):
            if mapping[x]!=mapping[y]:
                first = min(first,i)
                break
    return first if first<13 else 0


def calculate(before,after):
    old = unit_stats(before)
    new = unit_stats(after)
    verdict,net = grade(old,new)
    slower = sum(TIME[x]<TIME[y] for a,b in zip(before,after) for x,y in zip(a,b))
    faster = sum(TIME[x]>TIME[y] for a,b in zip(before,after) for x,y in zip(a,b))
    waits = sum(HELD[x] for tape in after for x in tape)
    return (verdict,net,slower,faster,waits,*(sum(z[i] for z in group)
            for i in (0,2) for group in (old,new)))


calculate = lru_cache(maxsize=65536)(calculate)


class Checker:
    def __init__(self,tag):
        self.tag = tag
        self.separate = tag.startswith("two_")
        self.width = 3 if tag.endswith("_dev") else 4
        strings = ["".join(x) for x in product("01",repeat=self.width)]
        self.words = [s for s in strings if self.width==3 or s[:2]!=s[2:]]
        self.training = {}
        self.past = {}
        self.state = {}
        self.profiles = defaultdict(lambda:[0]*19)
        self.parts = defaultdict(lambda:[0]*8)
        self.patterns = defaultdict(lambda:[0]*12)
        self.shifts = defaultdict(lambda:[0]*8)
        self.costs = defaultdict(lambda:[0]*7)
        self.cuts = Counter()
        self.opposite = defaultdict(Counter)
        self.forks = Counter()
        self.windows = self.encounters = self.pickups = self.masked = 0

    def own(self,word,previous,tape,kind="follow"):
        # A code reveals submit and return separately. At each decision, sum
        # previous waits in the relevant category and subtract prior outlays.
        key = word,previous,tape,kind
        if key in self.state:
            return self.state[key]
        entire = previous+tape
        arrivals = (word*24)[:len(entire)]
        delay_sum = [0]*4
        debits = [0]*4
        for i,x in enumerate(entire):
            if kind=="clear" and i<len(previous):
                continue
            if self.separate:
                j = 3 if not i else 1+int(arrivals[i])-int(arrivals[i-1])
            else:
                j = 0
            balance = delay_sum[j]-debits[j]
            choice = HELD[x]
            override = kind=="flip" and i==len(previous)
            if choice!=((balance>=5)^override):
                raise ValueError("incompatible with personal history",key,i,balance)
            if not override and kind!="clear":
                view = (arrivals[:i+1],entire[:i])
                match(self.past.setdefault(view,choice),choice,"same information")
            if choice:
                debits[j] += min(balance,5)
            delay_sum[j] += TIME[x]-1-int(choice)
        outcome = tuple(a-b for a,b in zip(delay_sum,debits,strict=True))
        self.state[key] = outcome
        return outcome

    def measure(self,cost,route,arm,left,right):
        label,net,bad,good,waits,t0,t1,l0,l1 = calculate(left,right)
        joint = set(label)=={"+"}
        harmed = "-" in label
        if cost==0 and arm not in ("over_reset","over_donor") and net>0:
            raise ValueError("net saving at no setup cost")
        array = self.profiles[cost,route,arm]
        for i,v in enumerate((1,joint,harmed,net,net>0,net<0,net>0 and harmed,
                              net==0 and harmed,bad==0,bad==0 and joint,bad,good,waits,
                              t0,t1,l0,l1,label=="++-",label=="++=")):
            array[i] += v
        if arm=="local":
            for who,sign,z1,z2 in zip(route,label,unit_stats(left),unit_stats(right),strict=True):
                a = self.parts[cost,route,who]
                for i,v in enumerate((sign=="+",sign=="-",*z1,*z2)):
                    a[i] += v
        return label

    def start(self,cost):
        training = iter(source(self.tag,"warm_"+str(cost)))
        for a,b,priority in product(self.words,self.words,("AB","BA")):
            row = next(training)
            match((row["a"],row["b"],row["front"]),(a,b,priority),"warm order")
            tapes = read(row["warm"])
            site = surfaces(cost,priority,(a,b))
            cleared(tapes,resubmit(site,decode(tapes)))
            for word,tape in zip((a,b),tapes,strict=True):
                self.own(word,"",tape)
            base = tuple("".join(str(x) for x in col)
                         for col in zip(*resubmit(site,[(0,0)]*12)))
            self.measure(cost,"AB","training",base,tapes)
            self.training[a,b,priority] = tapes,base
            self.pickups += 24
        match(next(training,None),None,"extra warm record")

    def compare_views(self,cost,words,order,own,forced):
        wait,go = (own,forced) if HELD[own[0][0]] else (forced,own)
        for count,group in ((1,"one"),(12,"all")):
            u = unit_stats(tuple(s[:count] for s in wait))
            v = unit_stats(tuple(s[:count] for s in go))
            hold,net = grade(v,u)
            move,_ = grade(u,v)
            strict = "wait" if hold=="++" else "go" if move=="++" else "tie"
            for k,branch in (("strict",strict),("net","wait" if net>0 else "go" if net<0 else "tie")):
                self.opposite[cost,group+"_"+k,words[:2],order][branch] += 1

    def masks(self,row,cost,words,old,base,work,site,actions):
        group = tuple(row[k] for k in ("a","b","c","order"))
        match(group,(*words,actions),"mask case order")
        status = {}
        choices = {}
        free = surfaces(0,actions,words)
        lower = sum(map(sum,resubmit(free,[(0,0,0)]*12)))
        for side in MASKS:
            tapes = base if side=="none" else work if side=="ABC" else read(row[side])
            choices[side] = tapes
            events = decode(tapes)
            cleared(tapes,resubmit(site,events))
            for k,w,past,tape in zip("ABC",words,old,tapes,strict=True):
                if k in side:
                    self.own(w,past,tape)
                elif any(HELD[x] for x in tape):
                    raise ValueError("passive actor held")
            result,net = grade(unit_stats(base),unit_stats(tapes))
            status[side] = result
            minimum = sum(map(sum,resubmit(free,events)))
            toll = minimum-lower
            if toll<0:
                raise ValueError("negative extra time")
            effect = (sum(z[0] for z in unit_stats(base))-lower
                      -sum(z[0] for z in unit_stats(tapes))+minimum)
            match(effect-toll,net,"setup decomposition")
            counts = self.costs[cost,side]
            for i,v in enumerate((1,result=="+++",result=="++-","-" in result,net,effect,toll)):
                counts[i] += v
        self.masked += 1
        full = status["ABC"]=="+++"
        partial = "+++" in [status[n] for n in MASKS[1:7]]
        loss = status["ABC"]=="++-"
        exposed = status["AB"]=="++-"
        same = choices["AB"]==work
        backfire = unit_stats(work)[2][0]>unit_stats(base)[2][0]
        metrics = self.patterns[cost]
        for i,value in enumerate((1,full,full and not partial,partial,partial and not full,loss,
                                  exposed,loss and exposed,exposed and not loss,loss and not exposed,
                                  loss and not any(HELD[x] for x in work[2]),loss and exposed and same)):
            metrics[i] += value
        self.cuts[cost,"all_c_total_rise"] += loss and backfire
        self.cuts[cost,"all_no_c_total_rise"] += loss and not backfire

    def case(self,cost,route,words,order,row,extra):
        self.encounters += 1
        match(tuple(row[x] for x in ("a","b","c","order")),(*words,order),"scenario ID")
        word = dict(zip("ABC",words))
        actual = tuple(word[x] for x in route)
        priority = "".join(x for x in order if x in route)
        first = "".join(x for x in order if x!="C")
        previous,baseline = self.training[words[0],words[1],first]
        alternate = "".join("1" if x=="0" else "0" for x in words[1])
        exchange = self.training[words[0],alternate,first][0][0]
        previous = dict(zip("ABC",previous+("1"*12,)))
        baseline = dict(zip("ABC",baseline+("1"*12,)))
        history = tuple(previous[x] for x in route)
        site = surfaces(cost,priority,actual)
        tapes = {}
        for arm in ("base","fixed","local","donor","reset","toggle"):
            if arm=="toggle" and route!="AC":
                match(row[arm],"-","unexpected flip")
                continue
            view = read(row[arm])
            actions = decode(view)
            cleared(view,resubmit(site,actions))
            self.pickups += len(route)*12
            tapes[arm] = view
            for letter,pattern,old,new in zip(route,actual,history,view,strict=True):
                if arm in ("base","fixed"):
                    if any(HELD[q]!=(arm=="fixed") for q in new):
                        raise ValueError("fixed schedule")
                else:
                    kind = "clear" if arm=="reset" else "flip" if arm=="toggle" and letter=="A" else "follow"
                    self.own(pattern,exchange if arm=="donor" and letter=="A" else old,new,kind)
        base = tapes["base"]
        own = tapes["local"]
        for arm in ("fixed","reset","donor","local"):
            self.measure(cost,route,arm,base,tapes[arm])
        for arm in ("reset","donor"):
            self.measure(cost,route,"over_"+arm,tapes[arm],own)
        for arm,field,attribute in (("base","first_wait",HELD),("base","first_effect",TIME),
                                    ("reset","reset_fork",HELD),("donor","donor_fork",HELD)):
            t = difftime(own,tapes[arm],attribute)
            match(t,int(row[field]),field)
            self.forks[cost,route,field,t] += 1
        observed = dict(zip(route,own))
        instant = dict(zip(route,base))
        events = decode(own)
        phases = check_phases(cost,priority,actual,events)
        match(row["phases"],phases,"rotations")
        local = phases[0]
        fresh = tag_for(grade(unit_stats(base),unit_stats(tapes["reset"]))[0])
        donor = tag_for(grade(unit_stats(base),unit_stats(tapes["donor"]))[0])
        s = self.shifts[cost,route]
        for i,v in enumerate((1,phases.count("J"),phases.count("H"),phases.count("N"),
                              fresh=="J" and local!="J",fresh!="J" and local=="J",
                              donor=="J" and local!="J",donor!="J" and local=="J")):
            s[i] += v
        if route=="ABC":
            match((row["departed"],row["cycle"]),("-","-"),"extra data")
            self.masks(next(extra),cost,words,history,base,own,site,order)
        else:
            name = "C" if route=="AB" else "B"
            observed[name] = row["departed"]
            instant[name] = "1"*12
            self.own(word[name],previous[name],observed[name])
            match([TIME[x]-int(HELD[x]) for x in observed[name]],[1]*12,"separate service")
            self.pickups += 12
            seed = tuple(self.own(z,"",h) for z,h in zip(actual,history,strict=True))
            pattern = limit_cycle(cost,priority,actual,self.separate,seed)
            match(pattern,row["cycle"],"repeating state")
            self.cuts[cost,route,"finite_turn"] += rotating(events,False)
            self.cuts[cost,route,"finite_joint"] += rotating(events,False) and local=="J"
            if pattern=="cut":
                self.cuts[cost,route,"cut"] += 1
            else:
                _,n,turn,label,_ = pattern.split(".")
                self.cuts[cost,route,"closed"] += 1
                self.cuts[cost,route,"cyclic_turn"] += int(turn)
                self.cuts[cost,route,"cyclic_joint"] += turn=="1" and label=="++"
                self.cuts[cost,route,"joint_in_cycle"] += label=="++"
                self.cuts[cost,route,"max_period"] = max(self.cuts[cost,route,"max_period"],int(n))
            if route=="AC":
                self.compare_views(cost,words,order,own,tapes["toggle"])
        for names,kind in ((route,"full_active"),("ABC","full_everyone")):
            left = tuple(baseline[i]+instant[i] for i in names)
            right = tuple(previous[i]+observed[i] for i in names)
            self.measure(cost,route,kind,left,right)

    def run(self):
        for cost in (0,2):
            self.start(cost)
            additional = iter(source(self.tag,"masks_"+str(cost)))
            for route in ("AB","AC","ABC"):
                panel = iter(source(self.tag,route+"_"+str(cost)))
                for words in product(self.words,repeat=3):
                    for rank in permutations("ABC"):
                        self.case(cost,route,words,"".join(rank),next(panel),additional)
                match(next(panel,None),None,"extra case")
            match(next(additional,None),None,"extra mask")
        match(self.encounters,36*len(self.words)**3,"denominator")
        match(self.masked*3,self.encounters,"missing intervention")
        self.check_counts()
        return (self.tag,self.encounters,self.pickups,len(self.past),self.masked*8)

    def check_counts(self):
        def take(row,fields):
            return [int(row[x]) for x in fields.split()]
        for row in source(self.tag,"totals"):
            key = int(row["cost"]),row["route"],row["arm"]
            fields = ("runs joint any_harm net net_up net_down net_up_harm transfer "
                      "no_slower joint_no_slower slower faster held time_before time_after "
                      "late_before late_after ab_only_harm ab_only_neutral")
            match(self.profiles.pop(key),take(row,fields),key)
            match(int(row["runs"]),sum(take(row,"joint any_harm other")),key)
            match(int(row["runs"]),sum(take(row,"net_up net_down net_flat")),key)
        for row in source(self.tag,"sides"):
            if row["arm"]=="local":
                key = int(row["cost"]),row["route"],row["party"]
                fields = ("better harmed total_before worst_before late_before "
                          "total_after worst_after late_after")
                match(self.parts.pop(key),take(row,fields),key)
        for row in source(self.tag,"history"):
            key = int(row["cost"]),row["route"]
            fields = "cases J H N reset_only local_only donor_only retained_only"
            match(self.shifts.pop(key),take(row,fields),key)
            for k in ("finite_turn","finite_joint","closed","cut","cyclic_turn","cyclic_joint",
                      "joint_in_cycle","max_period"):
                match(self.cuts[key+(k,)],int(row[k]),(key,k))
        groups = defaultdict(Counter)
        for (c,name,words,order),counts in self.opposite.items():
            g = groups[c,name]
            g.update(counts)
            g["groups"] += 1
            g["opposite"] += counts["go"]>0 and counts["wait"]>0
        for row in source(self.tag,"opposite"):
            k = int(row["cost"]),row["test"]
            totals = groups.pop(k)
            for metric in ("go","wait","tie","groups","opposite"):
                match(totals[metric],int(row[metric]),(k,metric))
        for row in source(self.tag,"incidence"):
            c = int(row["cost"])
            fields = ("cases all_joint only_all any_partial partial_not_all all_ab_loss "
                      "ab_loss_with_c_fixed both_losses fixed_c_only adaptive_c_only no_c_wait "
                      "both_same_trace")
            match(self.patterns.pop(c),take(row,fields),"participation masks")
            for metric in ("all_no_c_total_rise","all_c_total_rise"):
                match(self.cuts[c,metric],int(row[metric]),metric)
        for row in source(self.tag,"groups"):
            k = int(row["cost"]),row["adaptive"]
            fields = "cases joint ab_c_loss harmed saved setup_avoided no_setup_charge"
            match(self.costs.pop(k),take(row,fields),k)
        for row in source(self.tag,"forks"):
            k = int(row["cost"]),row["route"],row["kind"],int(row["first"])
            match(self.forks.pop(k),int(row["cases"]),k)
        if any((self.profiles,self.parts,self.patterns,self.costs,self.shifts,self.forks,groups)):
            raise ValueError("missing summary")


def records():
    answer = ["panel,settings,job_cells,distinct_local_views,mask_runs"]
    for tag in ("one_dev","two_dev","one_new","two_new"):
        checked = Checker(tag).run()
        answer.append(",".join(map(str,checked)))
        print("Independent clock replay",answer[-1],flush=True)
    return "\n".join(answer)+"\n"


if __name__=="__main__":
    report = records()
    with (ROOT/"audited.csv").open("x",encoding="utf-8") as f:
        f.write(report)
