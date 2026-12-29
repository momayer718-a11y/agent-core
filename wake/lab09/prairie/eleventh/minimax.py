"""Enumerate ambiguous information states, then solve a finite AND-OR problem."""
import csv
from heapq import heappush,heappop
from itertools import product
import sys


CAP = 30_000


def game(d,group):
    size = d+1
    first = low = 0
    possible = [0,0,0]
    weights = (size*size,size,1)
    delta = [weights[i-1]-weights[i] for i in range(3)]
    for i,q in enumerate(product(range(size),repeat=3)):
        if sum(q) in (0,3*d):
            continue
        first |= 1<<i
        if 2*sum(q)<3*d:
            low |= 1<<i
        for j in range(3):
            if q[j] and q[j-1]<d:
                possible[j] |= 1<<i
    nodes = [first]
    ids = {first:1}
    # Node 0 denotes a known side. Each command has a set of response branches.
    graph = [[]]
    commands = 0
    for state in nodes:
        hit = [state&m for m in possible]
        targets = [(h<<a if a>0 else h>>(-a)) for h,a in zip(hit,delta)]
        actions = []
        for mask in (range(1,8) if group else (1,2,4)):
            miss = state
            branch = []
            for i in range(3):
                if mask>>i&1 and hit[i]:
                    miss &= ~hit[i]
                    branch.append((targets[i],0))
            if miss:
                branch.append((miss,1))
            commands += 1
            action = []
            for target,loss in branch:
                z = 0
                if target&low and target&~low:
                    if target not in ids:
                        if len(nodes)>=CAP:
                            return [len(nodes),commands,'cut','?']
                        nodes.append(target)
                        ids[target] = len(nodes)
                    z = ids[target]
                action.append((z,loss))
            actions.append(action)
        graph.append(actions)
    return [len(nodes),commands,'done',solve(graph)]


def solve(graph):
    parents = [[] for _ in graph]
    for u,options in enumerate(graph):
        for replies in options:
            rec = [len(replies),0,u]
            for v,cost in replies:
                parents[v].append((rec,cost))
    done = set()
    heap = [(0,0)]
    while heap:
        value,v = heappop(heap)
        if v in done:
            continue
        done.add(v)
        if v==1:
            return value
        for action,cost in parents[v]:
            action[1] = max(action[1],value+cost)
            action[0] -= 1
            if not action[0]:
                heappush(heap,(action[1],action[2]))
    return 'inf'


def tables():
    raw = [['d','interface','ambiguous','commands_examined','status','min_worst_refusals']]
    for d in (1,3,5):
        for group in (False,True):
            raw.append([d,'group' if group else 'single',*game(d,group)])
    return [raw]


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(tables()[0])
