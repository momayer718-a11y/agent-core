"""Chronological runner. The observer is a fresh, standard-library-only interpreter."""

from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

from devices import BASE, CODES, Device, FUNCTIONS, effects, encode, minimal, train_tape

ROOT = Path(__file__).resolve().parent
RULES = ("full","partial","positive","negative","fixed","last","most")
MODES = ("direct","shadow","sync")
FIELDS = ("runs","ticks","first_runs","clean_runs","old_wrong","old_unanswered","held","saved",
          "cost","kept","left","clean_cost","correct","wrong","unresolved","conflict","local_correct",
          "lead_sum","lead_positive","ever","first_wrong","changed","final_clean_answer","clean_wrong")
RAW = ("rule","swap","word","physical","split","visible","T","influence","first_choices","at_T",
       "last","loss_times","partial_path","positive_path")


def csv(lines):
    return "".join(",".join(map(str,row))+"\n" for row in lines)


def packed(obj):
    return json.dumps(obj,separators=(",",":"))


def digest(obj):
    return sha256(packed(obj).encode()).hexdigest()


def label(value):
    return "!" if value=="-" else value if len(value)==1 else "?"


def visible(log):
    return any((i//9)%3<2 and (i//3)%3<2 and i%3<2 and (i//9)%3!=(i//3)%3
               for i in map(CODES.index,log))


def plain(events, before, swap, mode):
    return "".join(encode(*e) for e in events)


class Trial:
    __slots__ = ("word","device","events","effects","log","judgments","old","split","visible_at")

    def __init__(self, word, device):
        self.word, self.device = word, device
        self.events, self.effects, self.judgments = [], [], []
        self.old, self.split, self.visible_at = [], 0, 0

    def observe(self, t, row):
        self.judgments.append(row)
        if not self.visible_at and visible(self.log):
            self.visible_at = t

    def step(self,t,old):
        q = int(self.word[t-1])
        self.old.append(old[q])
        a,b,y,code = self.device.operate(t,q)
        self.events.append((q,a,b,y))
        self.effects.append(code)
        if not self.split and a!=b:
            self.split = t


def rounds(sub, family, mode, rule, swap, subset, old, horizon, view, book):
    for t in range(1,horizon+2):
        for sample in subset:
            sample.log = view(sample.events,t,swap,mode)
        logs = sorted({sample.log for sample in subset})
        print(packed(logs), file=sub.stdin, flush=True)
        rows = json.loads(sub.stdout.readline())
        advice = dict(zip(logs,rows,strict=True))
        # No current request has yet been submitted. Freeze the entire range.
        book.clock.append((family,mode,rule,swap,t,len(subset),len(logs),digest([logs,rows])))
        for sample in subset:
            sample.observe(t,advice[sample.log])
        if t<=horizon:
            for sample in subset:
                sample.step(t,old)


def outcome_path(path):
    d = next((t for t,c in enumerate(path,1) if c not in "!?"),0)
    change = next((t for t,c in enumerate(path,1) if d and t>d and c!=path[d-1]),0)
    return d,change


class Book:
    def __init__(self, h):
        self.h = h
        self.clock = [("family","condition","rule","swap","before","runs","unique","receipt_sha256")]
        self.training = [("family","condition","rule","swap","old_log","frozen","initial_tables")]
        self.stats = defaultdict(Counter)
        self.guesses = defaultdict(Counter)
        self.truth = defaultdict(Counter)
        self.traces = defaultdict(list)
        self.reasons = Counter()
        self.examples = {}
        self.alarms = Counter()

    def add(self, family, mode, rule, swap, sample):
        h = self.h
        physical = "".join(str(a*4+b*2+y) for _,a,b,y in sample.events)
        errors = [int(y!=old) for (_,a,b,y),old in zip(sample.events,sample.old,strict=True)]
        T = next((j for j,v in enumerate(errors,1) if v),0)
        target = "N" if mode=="shadow" else format(effects(rule,swap,"direct",()),"x")
        if T:
            _,a,b,y = sample.events[T-1]
            cell = 2*a+b
            effect = minimal(sample.effects[T-1],cell)
        else:
            cell = effect = -1
        nwrong = sum(errors)
        firsts, last, at, changes = "", "", "", ""
        paths = []
        for i,policy in enumerate(RULES,1):
            key = family,mode,rule,policy
            path = "".join(label(r[i]) for r in sample.judgments)
            paths.append(path)
            first, change = outcome_path(path)
            guess = path[T-1] if T else "."
            decided = guess not in "?!."
            correct = int(decided and guess==target)
            local = int(decided and minimal(int(guess,16),cell)==effect)
            lead = 0
            if correct:
                j = T-2
                while j>=0 and path[j]==guess:
                    lead += 1
                    j -= 1
            stops = [int(path[t] not in "!?" and bool(sample.judgments[t][0] & (1<<q)))
                     for t,(q,_,_,_) in enumerate(sample.events)]
            saved = sum(v*w for v,w in zip(stops,errors,strict=True))
            held = sum(stops)
            cost = held-saved
            final_answer = not T and path[-1] not in "!?"
            data = (1,h,int(bool(T)),int(not T),nwrong,0,held,saved,cost,h-nwrong-cost,nwrong-saved,
                    cost if not T else 0,correct,int(decided)-correct,int(guess=="?"),int(guess=="!"),
                    local,lead,lead>0,bool(first),bool(first and path[first-1]!=target),bool(change),
                    final_answer,final_answer and path[-1]!=target)
            self.stats[key].update(dict(zip(FIELDS,data,strict=True)))
            if T:
                group = family,mode,policy
                if decided:
                    self.guesses[group][guess] += 1
                self.truth[group][target] += 1
                self.alarms[family,mode,rule,policy,"saved_T" if stops[T-1] else "passed_T"] += 1
                if policy=="partial":
                    why = ("identified" if correct else "misidentified" if decided else
                           "inconsistent" if guess=="!" else
                           "no_split_yet" if not sample.split or sample.split>=T else
                           "no_complete_split_yet" if not sample.visible_at or sample.visible_at>T else
                           "multiple")
                    self.reasons[family,mode,rule,why] += 1
            firsts += format(first,"x")
            changes += format(change,"x")
            last += path[-1]
            at += guess
            status = "correct" if correct else "wrong" if decided else guess
            if (family,mode,rule,policy,status) not in self.examples:
                self.examples[family,mode,rule,policy,status] = (
                    swap,sample.word,physical,T,first,change,path,lead)
        self.traces[family,mode].append((rule,swap,sample.word,physical,sample.split,sample.visible_at,T,
                                        effect,firsts,at,last,changes,paths[1],paths[2]))

    def records(self):
        fields = ("family","condition","rule","policy")
        counts = [(*fields,*FIELDS)]
        totals = defaultdict(Counter)
        for key, values in sorted(self.stats.items()):
            counts.append((*key,*(int(values[f]) for f in FIELDS)))
            family,mode,rule,policy = key
            totals[family,mode,policy].update(values)
        comparison = [("family","condition","policy","first_runs","answered","correct","wrong",
                       "unresolved","conflict","rotated_num","rotated_den","local_correct",
                       "early_saved","false_stops","left","clean_cost")]
        for key,c in sorted(totals.items()):
            numerator = sum(n*self.truth[key][g] for g,n in self.guesses[key].items())
            denominator = c["first_runs"]
            saved = sum(self.alarms[key[0],key[1],rule,key[2],"saved_T"] for rule in FUNCTIONS)
            comparison.append((*key,denominator,c["correct"]+c["wrong"],c["correct"],c["wrong"],
                               c["unresolved"],c["conflict"],numerator,denominator,c["local_correct"],
                               saved,c["cost"],c["left"],c["clean_cost"]))
        reasons = [("family","condition","rule","reason","cases")]
        reasons.extend((*k,n) for k,n in sorted(self.reasons.items()))
        examples = [(*fields,"outcome","swap","word","physical","T","first","change","path","lead")]
        examples.extend((*k,*v) for k,v in sorted(self.examples.items()))
        alarm = [(*fields,"T_status","cases")]
        alarm.extend((*k,n) for k,n in sorted(self.alarms.items()))
        tables = {"clocks":self.clock,"old":self.training,"scores":counts,"compare":comparison,
                  "reasons":reasons,"alarm":alarm,"examples":examples}
        for (family,mode), data in self.traces.items():
            tables[family+"_"+mode] = [RAW,*data]
        return {name+str(self.h)+".csv":csv(lines) for name,lines in tables.items()}


def run(h, settings, conditions, view):
    book = Book(h)
    for family,params in settings.items():
        tapes = {(mode,rule,swap):train_tape(family,params,rule,swap,mode)
                 for mode,rule,swap in product(conditions,FUNCTIONS,range(2))}
        if len(set(tapes.values()))!=1:
            raise ValueError("different old records")
        tape = next(iter(tapes.values()))
        cmd = [sys.executable,"-I","-B",str(ROOT/"reader.py")]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as sub:
            print(packed(tape),file=sub.stdin,flush=True)
            old, permitted = json.loads(sub.stdout.readline())
            for mode,rule,swap in tapes:
                book.training.append((family,mode,rule,swap,tape,"".join(map(str,old)),permitted))
                subset = [Trial(format(i,"0"+str(h)+"b"),Device(family,params,rule,swap,mode))
                          for i in range(1<<h)]
                rounds(sub,family,mode,rule,swap,subset,old,h,view,book)
                for sample in subset:
                    book.add(family,mode,rule,swap,sample)
                del subset
            sub.stdin.close()
            if sub.wait():
                raise RuntimeError("observer failed")
    return book.records()


def records():
    return run(10,BASE,MODES,plain)


def save(data):
    for name,body in data.items():
        print(name,body.count("\n")-1,len(body))
        with (ROOT/name).open("x",encoding="utf-8") as f:
            f.write(body)


if __name__ == "__main__":
    save(records())
