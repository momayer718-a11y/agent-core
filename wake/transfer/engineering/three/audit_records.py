"""Independent old-record and timing audit. No imports from generators."""

from collections import Counter, defaultdict, deque
import csv
from hashlib import sha256
from itertools import product
import json
from math import lcm
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIGITS = "0123456789abcdefghijklmnopqrstuv"
DECODE = {c: (i//8, (i//4)%2, i%4) for i, c in enumerate(DIGITS)}


def check(ok, *context):
    if not ok:
        raise ValueError(context or "audit failure")


def read(name):
    with (ROOT / (name+".csv")).open(encoding="utf-8") as source:
        return list(csv.DictReader(source))


def raw_transition(kind, x, q):
    # A tuple of bits, or signed distance from the center.
    if kind == "shift":
        z = x[1:] + (int(q >= 2),)
        return x[0] * (q%2), sum(z), z
    z = (-2 if x == -2 else x-1) if q < 2 else (2 if x == 2 else x+1)
    return int(x >= 0 and q%2 == 1), 2-abs(z), z


def alphabet(kind):
    states = list(product((0, 1), repeat=3)) if kind == "shift" else list(range(-2, 3))
    return {x: [raw_transition(kind, x, q) for q in range(4)] for x in states}


def audit_fit(kind, table):
    init = next(iter(table))
    encoded = {}
    seen = set()
    for row in read("old"):
        if row["device"] != kind:
            continue
        word, x = "", init
        for c in row["tape"]:
            q, y, g = DECODE[c]
            p, s, x = table[x][q]
            check((p,s) == (y,g))
            word += str(q)
            encoded[word] = (p, s)
        seen.add(word)
    check(len(seen)==4096 and all(len(w)==6 for w in seen))
    # Derive literal continuation signatures from the log, independent of refinement.
    graph = json.loads((ROOT/"frozen.json").read_text(encoding="utf-8"))[kind]
    words = [""] + sorted(encoded, key=lambda w: (len(w), w))
    picked = False
    for r in read("fits"):
        if r["device"] != kind:
            continue
        k = int(r["depth"])
        endings = [s for s in words if 0 < len(s) <= k]
        classes, label = {}, {}
        for s in words:
            if len(s) + k <= 6:
                trace = tuple(encoded[s+tail] for tail in endings)
                label[s] = classes.setdefault(trace, len(classes))
        edges = defaultdict(set)
        for s, idx in label.items():
            if len(s) < 6-k:
                for q in range(4):
                    t = s + str(q)
                    y, g = encoded[t]
                    edges[idx, q].add((4*y+g, label[t]))
        conflicts = sum(len(options)>1 for options in edges.values())
        missing = len(classes)*4-len(edges)
        check((len(label), len(classes), missing, conflicts) ==
              tuple(int(r[f]) for f in ("prefixes","classes","missing_arcs","conflicting_arcs")))
        if not (missing or conflicts or picked):
            recovered = [[list(next(iter(edges[i, q]))) for q in range(4)] for i in range(len(classes))]
            check(recovered == graph and r["chosen"] == "1")
            picked = True
    check(picked)
    # Product closure from reset proves equality on both channels for these two actual devices.
    reached = {(init, 0)}
    work = deque(reached)
    while work:
        x, i = work.popleft()
        for q, (p, g, z) in enumerate(table[x]):
            code, j = graph[i][q]
            check(code == 4*p+g)
            if (z, j) not in reached:
                reached.add((z, j))
                work.append((z, j))
    check(len(reached) == len(graph) == len(table))
    return len(reached)


def distinction(table, a, b, horizon):
    # Literal word enumeration, including the first letter and the final request.
    split, now, short = 0, 0, "-"
    for n in range(1, horizon+1):
        for word in product(range(4), repeat=n):
            x, z = a, b
            for i, q in enumerate(word, 1):
                u, _, x = table[x][q]
                v, _, z = table[z][q]
                if u != v:
                    if i == n:
                        if short == "-":
                            short = "".join(map(str, word))
                        split |= 1 << q
                        if i == 1:
                            now |= 1 << q
                    break
    return now, split, short


class Literal:
    def __init__(self, table, length):
        self.table, self.h = table, length
        self.start = next(iter(table))
        self.cache = {}
        self.witness = {(a,b,n): distinction(table,a,b,n) for a,b in product(table,repeat=2)
                        for n in range(1,4)}
        self.free = {(): {self.start}}

    def closest(self, tape, sequence, first):
        if first is None:
            return {sequence[-1]}
        states = set()
        # Re-run complete candidate suffixes after literally replacing a single symbol.
        stop, gauge = first
        for i in range(stop+1):
            q0 = tape[i][0]
            for v in range(4):
                if q0 == v:
                    continue
                x = sequence[i]
                for j in range(i, len(tape)):
                    q, y, g = tape[j]
                    a, b, x = self.table[x][v if j==i else q]
                    if y != a or (gauge and g != b):
                        break
                else:
                    states.add(x)
        return states

    def advise(self, prefix):
        if prefix in self.cache:
            return self.cache[prefix]
        tape = [DECODE[s] for s in prefix]
        sequence = [self.start]
        first, mute = None, None
        signature = ()
        for index, (q, y, g) in enumerate(tape):
            a, b, x = self.table[sequence[-1]][q]
            if first is None and (a != y or b != g):
                first = (index, True)
            if mute is None and a != y:
                mute = (index, False)
            sequence.append(x)
            if self.h == 12:
                nxt = signature + (4*y+g,)
                if nxt not in self.free:
                    self.free[nxt] = {z for w in self.free[signature] for p,d,z in self.table[w]
                                      if p==y and d==g}
                signature = nxt
        old = sequence[-1]
        proposals = sum(y*(2**q) for q,(y,_,_) in enumerate(self.table[old]))
        candidates = self.closest(tape, sequence, first)
        quiet = self.closest(tape, sequence, mute)
        limit = min(3, self.h-len(tape))
        m1 = m3 = 0
        words = []
        for x in candidates:
            i, j, w = self.witness[old,x,limit]
            m1 |= i
            m3 |= j
            if w != "-":
                words.append(w)
        def immediate(states):
            return sum(1 << q for q in range(4)
                       if any(self.table[x][q][0] != self.table[old][q][0] for x in states))
        word = min(words, key=lambda w:(len(w),w), default="-")
        row = [proposals, m1, m3, immediate(quiet), int(not candidates), int(not quiet), word]
        if self.h == 12:
            paths = self.free[signature]
            row.extend((immediate(paths), int(not paths)))
        self.cache[prefix] = row
        return row


def population(h):
    if h == 6:
        words = ("".join(w) for w in product("0123",repeat=6))
        interventions = range(1,7)
    else:
        words = ("".join(str(2*a+int(b)) for a,b in zip(work, gate))
                 for gate in ("111111111111","001011010111") for work in product(range(2), repeat=12))
        interventions = (7,8,9)
    for w in words:
        yield w, "clean", 0
        yield w, "switch", h-2
        for t in interventions:
            yield w, "single", t
            yield w, "decoy", t
            if h==12:
                yield w, "double", t


def check_clock(device, h, reader):
    before = defaultdict(dict)
    locks = [bytearray() for _ in range(h)]
    tables = reader.table
    raw = {}
    for mode in (["all"] if h==6 else ["clean","switch","single","decoy","double"]):
        for r in read(f"{device}_{mode}{h}"):
            key = r["word"], r["mode"], int(r["at"])
            check(key not in raw)
            raw[key] = r
    totals = defaultdict(Counter)
    lead_distribution, lead_original = Counter(), Counter()
    prior_lead = defaultdict(Counter)
    blind = Counter()
    matched = Counter()
    for script, mode, at in population(h):
        source = raw.pop((script,mode,at))
        log = nominal = true = gauge = ""
        x = z = next(iter(tables))
        past = set()
        selected = {k: [] for k in ("one","three","mute","react","no_main","no_full")}
        if h==12:
            selected.update(free=[], no_free=[])
        plans = []
        wrong = []
        for t, q in enumerate(map(int, script),1):
            advice = reader.advise(log)
            plans.append(advice)
            before[t][log] = advice
            p = 1 << q
            for col,k in [(1,"one"),(2,"three"),(3,"mute")]:
                selected[k].append(bool(advice[col] & p))
            selected["react"].append(q in past)
            selected["no_full"].append(advice[4])
            selected["no_main"].append(advice[5])
            if h==12:
                selected["free"].append(bool(advice[7] & p))
                selected["no_free"].append(advice[8])
            proposal = int(bool(advice[0] & p))
            locks[t-1].append(8*q+4*proposal+2*selected["one"][-1]+(q in past))
            expected, g, x = tables[x][q]
            check(proposal==expected)
            opposite = (mode in ("decoy","single","double") and t==at) or (mode=="double" and t==at+1)
            y, auxiliary, z = tables[z][(q+2)%4 if opposite else q]
            if mode == "decoy":
                y = expected
            if mode == "switch" and t >= at and q in (1,3):
                y = int(not expected)
            if y != proposal:
                past.add(q)
                wrong.append(t-1)
            log += DIGITS[8*q+4*y+auxiliary]
            nominal += str(expected)
            true += str(y)
            gauge += str(auxiliary)
        first = wrong[0] if wrong else -1
        check((nominal,true,gauge,first+1)==(source["old"],source["actual"],source["gauge"],int(source["first"])))
        for k, actions in selected.items():
            check(int(source[k],16) == sum(2**j * int(value) for j,value in enumerate(actions)),script,k)
        if mode=="clean":
            reference = log
        if mode in ("single","double","switch") and wrong:
            blind[mode, reference[:first]==log[:first], selected["one"][first]] += 1
        if mode=="single":
            prior_log, prior_t, prior_plans = log,first,plans
        if mode=="decoy" and prior_t >= 0:
            check(log[:prior_t]==prior_log[:prior_t] and plans[:prior_t+1]==prior_plans[:prior_t+1] and not wrong)
        positions = {q: [j for j,s in enumerate(script) if s==q] for q in set(script)}
        for policy,col in (("one",1),("three",2),("mute",3),("onsite",1),("none",0),("all",0),("react",0),("free",7)):
            if policy=="free" and h!=12:
                continue
            actions = (selected["one"] if policy=="onsite" else selected[policy] if policy in selected
                       else [policy=="all"]*h)
            support_key = {"one":"no_full","three":"no_full","mute":"no_main",
                           "free":"no_free","onsite":"no_full"}.get(policy)
            missing = selected[support_key] if support_key else [False]*h
            include = bool(wrong and actions[first])
            early = include and policy!="onsite"
            lead = orig = 0
            if early:
                for i in reversed(range(first)):
                    if policy!="all" and not plans[i][col] & (1 << int(script[first])):
                        break
                    lead += 1
                lead_distribution[mode,policy,lead] += 1
                if h==6:
                    for i in reversed(range(first)):
                        if not actions[i]:
                            break
                        orig += 1
                    lead_original[mode,policy,orig] += 1
            if mode=="single" and wrong:
                matched[policy,int(include),int(include)] += 1
            stopped = sum(actions)
            saved = sum(actions[i] for i in wrong)
            cost = stopped - saved
            scale = 60 if h==6 else 27720
            first_units = saved_units = 0
            if stopped and wrong:
                for j in wrong:
                    same = positions[script[j]]
                    # Count hits over all cyclic rotations of the flags within this request.
                    units = sum(actions[i] for i in same) * (scale // len(same))
                    saved_units += units
                    if j==first:
                        first_units = units
            total = totals[mode, policy]
            total.update(runs=1,ticks=h,readable=script.count("1")+script.count("3"),
                         unanswered=0,pending=0,first_runs=int(bool(wrong)),clean_runs=int(not wrong),
                         old_wrong=len(wrong),old_correct=h-len(wrong),withheld=stopped,saved=saved,
                         cost=cost,kept=h-len(wrong)-cost,remaining=len(wrong)-saved,clean_cost=0 if wrong else cost,
                         early=int(early),onsite=int(include and not early),post=int(bool(wrong) and policy=="react"),
                         passed_T=int(bool(wrong) and not include),lead_sum=lead,lead_positive=int(lead>0),
                         matched_first_units=first_units,matched_saved_units=saved_units,
                         no_basis=sum(missing),no_basis_T=int(bool(wrong) and missing[first]))
            prior_lead[mode,policy].update(lead_sum=orig,lead_positive=int(orig>0))
    check(not raw)
    for row in read("scores"+str(h)):
        if row["device"]==device:
            values = totals[row["mode"],row["policy"]]
            check(len(row)==len(values)+4 and all(int(row[k])==v for k,v in values.items()),device,row["mode"],row["policy"])
    for row in read("before"+str(h)):
        if row["device"]==device:
            mapping = before[int(row["tick"])]
            keys = sorted(mapping)
            payload = json.dumps([keys,[mapping[s] for s in keys]],separators=(",",":")).encode()
            check(sha256(payload).hexdigest()==row["frozen_sha256"] and len(keys)==int(row["distinct"]))
    for row in read("onsite"+str(h)):
        if row["device"]==device:
            check(sha256(locks[int(row["tick"])-1]).hexdigest()==row["onsite_sha256"])
    for filename,counts in [("leads",lead_distribution),("first_leads",lead_original)]:
        if h==12 and filename.startswith("first"):
            continue
        expected = {(r["mode"],r["policy"],int(r["ticks"])):int(r["cases"])
                    for r in read(filename+str(h)) if r["device"]==device}
        check(expected==counts)
    if h==6:
        for r in read("first_scores6"):
            if r["device"]==device:
                key = r["mode"],r["policy"]
                check(all(int(r[f])==n for f,n in (dict(totals[key])|dict(prior_lead[key])).items()))
    expected = {(r["policy"],int(r["hit"]),int(r["false_stop"])):int(r["cases"])
                for r in read("paired"+str(h)) if r["device"]==device}
    check(expected==matched)
    check(not blind["single",False,False] and not blind["single",True,True])
    return sum(len(k) for k in before.values())


def audit():
    for kind in ("shift","stock"):
        table = alphabet(kind)
        count = audit_fit(kind, table)
        print(kind, "old observations and all-length product match", count, flush=True)
        for h in (6,12):
            unique = check_clock(kind,h,Literal(table,h))
            print(kind, h, "distinct prefixes independently checked", unique, flush=True)


if __name__=="__main__":
    audit()
