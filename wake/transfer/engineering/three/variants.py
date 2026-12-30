"""Bounds from access histories and pair distinctions, then finite countermodels."""

from collections import Counter, deque
from itertools import combinations, product
import json
from pathlib import Path

from lookahead import diverge

ROOT = Path(__file__).resolve().parent
TESTED = ("111111111111", "001011010111")


def csv(lines):
    return "".join(",".join(map(str, row))+"\n" for row in lines)


def model(graph, prefix, main=False):
    return {prefix+str(x): {str(q): [str(y//4 if main else y), prefix+str(z)]
                            for q,(y,z) in enumerate(row)}
            for x,row in enumerate(graph)}


def shortest(left, right, main=False):
    table = model(left, "a", main) | model(right, "b", main)
    w = diverge(table, ["a0", "b0"])
    return "".join(w) if w else "-"


def paths(graph):
    result = {0: ""}
    queue = deque([0])
    while queue:
        x = queue.popleft()
        for q, (_, z) in enumerate(graph[x]):
            if z not in result:
                result[z] = result[x] + str(q)
                queue.append(z)
    return result


def redirect(graph, x, q, z):
    graph[x][q] = [graph[x][q][0], z]


def change(old, source, q, copy_action, dest):
    graph = [list(row) for row in old]
    if copy_action < 0:
        redirect(graph, source, q, dest)
    else:
        graph.append(list(old[old[source][q][1]]))
        redirect(graph, source, q, len(old))
        redirect(graph, len(old), copy_action, dest)
    return graph


def differentiate(a, b, schedule):
    # Does any work-bit string with these gates distinguish the two devices?
    states = {(0, 0)}
    for digit in schedule:
        after = set()
        for x,y in states:
            for q in (int(digit), int(digit)+2):
                u, i = a[x][q]
                v, j = b[y][q]
                if u != v:
                    return True
                after.add((i,j))
        states = after
    return False


def extension(old, kind, count):
    # State 4 is reached by 200 on the shift line, by 2222 on the reservoir.
    new = [list(row) for row in old]
    place = origin = 4
    for _ in range(count):
        origin = old[origin][0][1]
        new.append(list(old[origin]))
        redirect(new, place, 0, len(new)-1)
        place = len(new)-1
    if kind == "shift":
        redirect(new, place, 2, 2)
    else:
        baseline = old[origin][0][1]
        redirect(new, place, 0, 0 if baseline>=2 else 2)
    return new


def play(graph, word):
    x, replies = 0, []
    for q in word:
        y, x = graph[x][int(q)]
        replies.append(y)
    return "".join(map(str,replies))


def records():
    old = json.loads((ROOT/"frozen.json").read_text(encoding="utf-8"))
    access = [("device","state","shortest_from_reset")]
    differences = [("device","left","right","joint_word")]
    variants = [("device","added","source","request","copy_request","dest","reachable",
                 "joint","main","matches_six","matches_both_twelve")]
    counts = Counter()
    hidden = {k: [] for k in old}
    ladder = [("device","extra","reachable","joint","main","old_codes","new_codes")]
    for kind, graph in old.items():
        ls = paths(graph)
        access.extend((kind,x,w or "-") for x,w in sorted(ls.items()))
        same = model(graph,"x")
        for a,b in combinations(range(len(graph)),2):
            w = diverge(same, ["x"+str(a),"x"+str(b)])
            differences.append((kind,a,b,"".join(w) if w else "-"))
        for extra in (0,1):
            for x,q,c,z in product(range(len(graph)),range(4),range(4) if extra else (-1,),range(len(graph))):
                new = change(graph,x,q,c,z)
                joint, main = shortest(graph,new), shortest(graph,new,True)
                passed = joint=="-" or len(joint)>6
                longer = -1
                if passed and joint!="-":
                    longer = int(not any(differentiate(graph,new,s) for s in TESTED))
                    if longer:
                        hidden[kind].append(new)
                counts[kind,extra,0 if joint=="-" else len(joint),longer] += 1
                variants.append((kind,extra,x,q,c,z,len(paths(new)),joint,main,int(passed),longer))
        for s in range(9):
            new = extension(graph,kind,s)
            joint, main = shortest(graph,new), shortest(graph,new,True)
            ladder.append((kind,s,len(paths(new)),joint,main,play(graph,main),play(new,main)))
    gates = [("read_schedule",*old,"covers_both")]
    for letters in product("01",repeat=12):
        schedule = "".join(letters)
        found = [sum(differentiate(old[k],g,schedule) for g in group) for k,group in hidden.items()]
        gates.append((schedule,*found,int(all(n==len(group) for n,group in zip(found,hidden.values())))))
    summary = [("device","added","length_or_zero","matches_both_twelve","constructions")]
    summary.extend((*key,n) for key,n in sorted(counts.items()))
    return {name+".csv": csv(table) for name,table in (
        ("access",access),("distinctions",differences),("variants",variants),
        ("counts",summary),("extension",ladder),("gates",gates))}


if __name__ == "__main__":
    for name, body in records().items():
        print(name, body.count("\n")-1, len(body))
        with (ROOT/name).open("x",encoding="utf-8") as file:
            file.write(body)
