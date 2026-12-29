"""Worst-case active observation without a timeout or refusal channel."""
from collections import Counter
from itertools import combinations
import csv
import sys

from ring import maps,reader

CAP = 20_000


def experiment(moves,S):
    advance = reader(moves,S)
    # Any state with an enabled hidden transition must eventually leave that
    # silent chain. At its sink at least one of the allowed labels must work.
    jam = {}
    for mask,row in enumerate(moves):
        if row and all(i in S for i,v in row):
            labels = sum(1<<S.index(i) for i,v in row)
            jam[labels] = jam.get(labels,0)|(1<<mask)
    memo = {}

    def actions(bits):
        if bits not in memo:
            memo[bits] = tuple(L for L,B in jam.items() if bits&B)
        return memo[bits]

    def study(u,v):
        nodes = [(u,v)]
        number = {(u,v):0}
        must = []
        links = []
        for a,b in nodes:
            choices = actions(a|b)
            assert choices
            must.append(choices)
            row = []
            for label,(x,y) in enumerate(zip(advance(a),advance(b),strict=True)):
                if x and y:
                    key = (x,y)
                    if key not in number:
                        if len(number)==CAP:
                            return [CAP,'?','?'],[]
                        number[key] = len(nodes)
                        nodes.append(key)
                    row.append((label,number[key]))
                elif x or y:
                    row.append((label,-1 if x else -2))
            links.append(row)
        base = ranks(links,must,False)
        live = ranks(links,must,True)
        strategy = policy(S,links,live) if live[0] else []
        return [len(nodes),base[0] or 'inf',live[0] or 'inf'],strategy

    return study


def ranks(links,must,controlled):
    values = [0]*len(links)
    todo = list(range(len(links)))
    t = 0
    while todo:
        t += 1
        won = []
        for i in todo:
            mask = sum(1<<label for label,j in links[i] if j<0 or values[j])
            if controlled:
                success = all(mask&required for required in must[i])
            else:
                success = mask.bit_count()==len(links[i])
            if success:
                won.append(i)
        if not won:
            break
        for i in won:
            values[i] = t
        if values[0]:
            break
        todo = [i for i in todo if not values[i]]
    return values


def policy(S,links,ranks):
    # Expose only reachable information states. A negative successor declares a side.
    plan = []
    states = [0]
    ids = {0:0}
    for i in states:
        permitted = []
        for label,j in links[i]:
            if j>=0:
                if not 0<ranks[j]<ranks[i]:
                    continue
                if j not in ids:
                    ids[j] = len(states)
                    states.append(j)
                dest = str(ids[j])
            else:
                dest = 'K' if j==-1 else 'L'
            permitted.append(str(S[label])+'>'+dest)
        plan.append([ids[i],ranks[i],' '.join(permitted)])
    return plan


def tables():
    data = [['n','sensors','K','L','beliefs','passive','active','policy_states']]
    report = [['n','cases','forever','rescued','faster','equal_finite','cut','largest_graph']]
    plans = [['n','sensors','K','L','state','remaining','open_and_successor']]
    first = True
    for n in range(3,10):
        moves,seeds = maps(n)
        count = Counter()
        if n==9:
            cases = [(0,3,6)]
        else:
            cases = [(0,*c) for i in range(n) for c in combinations(range(1,n),i)]
        for S in cases:
            study = experiment(moves,S)
            ports = ''.join(map(str,S))
            for k,l in ([(4,5)] if n==9 else combinations(range(1,n),2)):
                key = [n,ports,k,l]
                row,plan = study(seeds[k],seeds[l])
                size,old,new = row
                count['cases'] += 1
                count['max'] = max(count['max'],size)
                data.append([*key,*row,len(plan)])
                if new=='?':
                    count['cut'] += 1
                elif new=='inf':
                    assert old=='inf'
                    count['forever'] += 1
                elif old=='inf':
                    count['rescued'] += 1
                    if first or key==[8,'0246',2,6]:
                        plans.extend([*key,*x] for x in plan)
                    first = False
                else:
                    assert old>=new
                    count['faster' if old>new else 'equal'] += 1
        report.append([n,*(count[x] for x in ('cases','forever','rescued','faster','equal','cut','max'))])
    assert len(data)==4094
    return data,report,plans


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(tables()[int(sys.argv[1])])
