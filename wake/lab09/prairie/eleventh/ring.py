"""Erase the hidden events of the physical graph. No arc-count reduction here."""
from collections import deque
import csv
from itertools import combinations
import sys

CAP = 100_000


def maps(n):
    # A bit in a support set denotes one complete n-edge orientation.
    seeds = [0]*(n+1)
    moves = []
    for mask in range(1<<n):
        k = mask.bit_count()
        seeds[k] |= 1<<mask
        available = []
        for i in range(n):
            a,b = 1<<((i-1)%n),1<<i
            if mask&b and not mask&a:
                available.append((i,mask^a^b))
        assert bool(available)==(0<k<n)
        moves.append(available)
    return moves,seeds


def reader(moves,S):
    # Only one silent reachability closure per physical state and sensor set.
    reach = []
    for seed in range(len(moves)):
        stack = [seed]
        visited = 1<<seed
        while stack:
            for label,other in moves[stack.pop()]:
                if label not in S and not (visited>>other)&1:
                    visited |= 1<<other
                    stack.append(other)
        reach.append(visited)
    lookup = {label:i for i,label in enumerate(S)}
    outputs = [[(lookup[i],reach[d]) for i,d in row if i in S] for row in moves]
    memo = {}

    def advance(support):
        if support not in memo:
            bits = support
            groups = [0]*len(S)
            while bits:
                one = bits&-bits
                for i,new in outputs[one.bit_length()-1]:
                    groups[i] |= new
                bits ^= one
            memo[support] = tuple(groups)
        return memo[support]

    return advance


def common_graph(edges):
    # Remove leaves to get the nodes with infinite continuations.
    back = [[] for _ in edges]
    left = []
    height = [0]*len(edges)
    for i,row in enumerate(edges):
        left.append(len(row))
        for _,j in row:
            back[j].append(i)
    queue = deque(i for i,k in enumerate(left) if not k)
    while queue:
        j = queue.popleft()
        for i in back[j]:
            height[i] = max(height[i],height[j]+1)
            left[i] -= 1
            if not left[i]:
                queue.append(i)
    if not left[0]:
        return [str(height[0]+1),'-','-']
    path = {}
    tail = []
    i = 0
    while i not in path:
        path[i] = len(tail)
        b,i = next((b,j) for b,j in edges[i] if left[j])
        tail.append(str(b))
    z = path[i]
    return ['inf',''.join(tail[:z]) or '-',''.join(tail[z:])]


def compare(S,advance,u,v):
    # Paths with one side empty have already certified that direction.
    starts = [(u,v)]
    ids = {(u,v):0}
    paths = ['']
    edges = []
    only = ['-','-']
    for here,(a,b) in enumerate(starts):
        row = []
        for s,x,y in zip(S,advance(a),advance(b),strict=True):
            if not (x and y):
                if (x or y) and only[not x]=='-':
                    only[not x] = paths[here]+str(s)
                continue
            key = (x,y)
            if key not in ids:
                if len(ids)==CAP:
                    return [CAP,'cut',*only,'?','-','-']
                ids[key] = len(ids)
                starts.append(key)
                paths.append(paths[here]+str(s))
            row.append((s,ids[key]))
        edges.append(row)
    return [len(ids),'done',*only,*common_graph(edges)]


def tables():
    raw = [['n','sensors','K','L','joint_states','status','K_only','L_only',
            'guarantee','prefix','loop']]
    stats = [['n','r','cases','same_catalogue','one_included','incomparable',
              'common_forever','finite','cut','largest_graph']]
    for n in range(3,10):
        moves,seeds = maps(n)
        for r in (1,2,3):
            t = [n,r,0,0,0,0,0,0,0,0]
            for extra in combinations(range(1,n),r-1):
                S = (0,*extra)
                advance = reader(moves,S)
                for k,l in combinations(range(1,n),2):
                    ans = compare(S,advance,seeds[k],seeds[l])
                    raw.append([n,''.join(map(str,S)),k,l,*ans])
                    nodes,status,a,b,g,_,_ = ans
                    t[2] += 1
                    t[9] = max(t[9],nodes)
                    if status=='cut':
                        t[8] += 1
                        continue
                    t[3+(a!='-')+(b!='-')] += 1
                    t[6+(g!='inf')] += 1
            stats.append(t)
    assert len(raw)==2227
    return raw,stats


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(tables()[int(sys.argv[1])])
