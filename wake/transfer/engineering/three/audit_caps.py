"""Alternative checks by paired breadth-first search and sets of gate schedules."""

from collections import Counter, deque
from itertools import product
import json

from audit_records import ROOT, check, read


def shortest(a, b, channel, initial=(0, 0)):
    # Full ordered product. No connected-component pruning.
    queue = deque([(initial, "")])
    visited = {initial}
    while queue:
        (x, z), word = queue.popleft()
        for q in range(4):
            y, u = a[x][q]
            t, v = b[z][q]
            if y//channel != t//channel:
                return word + str(q)
            if (u, v) not in visited:
                visited.add((u, v))
                queue.append(((u, v), word+str(q)))
    return "-"


def radius(graph):
    found = {0: ""}
    for x in range(len(graph)):
        seen = len(found)
        for u in sorted(list(found), key=lambda i: found[i]):
            for q, (_, v) in enumerate(graph[u]):
                found.setdefault(v, found[u]+str(q))
        if len(found) == seen:
            break
    return found


def schedules(old, new, masks):
    # Bit i denotes the 12-bit schedule for i. Propagate every program at once.
    active = {(0,0): (1 << 4096)-1}
    found = 0
    for mask in masks:
        after = {}
        for (x,z), possible in active.items():
            for q in range(4):
                selected = possible & mask[q%2]
                if not selected:
                    continue
                r, u = old[x][q]
                s, v = new[z][q]
                if r != s:
                    found |= selected
                else:
                    after[u,v] = after.get((u,v),0) | selected
        active = after
    return found


def mutant(old, a, request, other, z):
    n = len(old)
    duplicate = old[a][request][1]
    def arc(x,q):
        p,y = old[x if x<n else duplicate][q]
        if (x,q)==(a,request):
            y = n if other != -1 else z
        elif x==n and q==other:
            y = z
        return p,y
    return [[arc(i,q) for q in range(4)] for i in range(n+int(other!=-1))]


def corridor(old, kind, count):
    # Direct construction of the states in the delay path.
    n = len(old)
    out = []
    for x in range(n+count):
        copy = x-n+1
        origin = x if x<n else 0 if kind=="shift" else max(4-copy, 0)
        out.append([list(e) for e in old[origin]])
        if x==4 or x>=n:
            stage = 0 if x==4 else copy
            if stage<count:
                out[x][0][1] = n+stage
            elif kind=="shift":
                out[x][2][1] = 2
            else:
                out[x][0][1] = 0 if stage<=1 else 2
    return out


def audit():
    graphs = json.loads((ROOT/"frozen.json").read_text(encoding="utf-8"))
    masks = [[sum(1<<i for i in range(4096) if (i>>k)%2==g) for g in (0,1)]
             for k in reversed(range(12))]
    used = (1 << 4095) | (1 << int("001011010111",2))
    totals = {}
    for kind, graph in graphs.items():
        n = len(graph)
        path = radius(graph)
        check(path == {int(r["state"]):r["shortest_from_reset"].strip("-")
                       for r in read("access") if r["device"]==kind})
        lengths = []
        for r in read("distinctions"):
            if r["device"]==kind:
                word = shortest(graph, graph, 1, (int(r["left"]), int(r["right"])))
                check(word == r["joint_word"] and word != "-")
                lengths.append(len(word))
        check(len(lengths)==n*(n-1)//2 and max(map(len,path.values()))+1+max(lengths)==6)
        unseen = set(product(range(n), range(4), range(-1,4), range(n)))
        exposed = []
        for row in read("variants"):
            if row["device"]!=kind:
                continue
            key = tuple(int(row[s]) for s in ("source","request","copy_request","dest"))
            unseen.remove(key)
            alt = mutant(graph, *key)
            check(len(radius(alt))==int(row["reachable"]))
            joint = shortest(graph,alt,1)
            main = shortest(graph,alt,4)
            check(joint==row["joint"] and main==row["main"])
            matching = joint=="-" or len(joint)>6
            check(int(matching)==int(row["matches_six"]))
            if matching and joint!="-":
                check(len(joint)==7 and len(alt)==n+1)
                detected = schedules(graph,alt,masks)
                in_both = not (detected & used)
                check(int(in_both)==int(row["matches_both_twelve"]))
                if in_both:
                    check(key[1]%2==key[2]%2==0)
                    exposed.append(detected)
            else:
                check(row["matches_both_twelve"]=="-1")
        check(not unseen)
        totals[kind] = exposed
        for row in read("extension"):
            if row["device"]!=kind:
                continue
            s = int(row["extra"])
            graph2 = corridor(graph,kind,s)
            check(len(radius(graph2)) == len(graph2) == n+s)
            for field,divisor in (("joint",1),("main",4)):
                w = shortest(graph,graph2,divisor)
                check(w==row[field] and len(w)==s+6)
    complete = Counter()
    for row in read("gates"):
        gates = row["read_schedule"]
        bit = 1 << int(gates,2)
        flags = []
        for kind, words in totals.items():
            k = sum(bool(w & bit) for w in words)
            check(k == int(row[kind]))
            yes = k==len(words)
            start = 3 if kind=="shift" else 4
            check(k in (0,len(words)) and yes==("00" in gates[start:start+7]))
            complete[kind] += int(yes)
            flags.append(yes)
        check(int(all(flags)) == int(row["covers_both"]))
        complete["both"] += int(all(flags))
    check(complete == {"shift":3008, "stock":3008, "both":2800})
    print("Product audit: 1780 constructions, all 4096 gate schedules, 18 extension cases",flush=True)


if __name__=="__main__":
    audit()
