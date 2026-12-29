"""Blind finite schedules. Planning enumerates all goals. Execution never reads one."""
from csv import DictReader
from first import label
from menus import Relative, choices, csv, rename


def selected(data,n):
    best = {}
    for row in DictReader(data['counts']):
        if int(row['n'])==n and row['first_robust']:
            best.setdefault(row['cea'],tuple(row['first_robust'].split('+')))
    main = '001110'
    all_orders = tuple(choices(n)[0])
    picked = best.get(main,all_orders)
    yield main,picked
    if best and picked==all_orders:
        other = min(best,key=lambda c:(len(best[c]),c))
        if len(best[other])<len(picked):
            yield other,best[other]


def target_tables(graph,orders,targets):
    aliases = [[rename(o,t) for o in orders] for t in targets]
    all_edges = graph.columns(sorted({order for row in aliases for order in row}))
    return [[all_edges[w] for w in row] for row in aliases]


def distances(graph,tables):
    back = [[] for i in range(graph.size)]
    for column in tables:
        for i,j in enumerate(column):
            back[j].append(i)
    queue = graph.goals.copy()
    d = [-1]*graph.size
    for i in queue:
        d[i] = 0
    for i in queue:
        for j in back[i]:
            if d[j]<0:
                d[j] = d[i]+1
                queue.append(j)
    if -1 in d:
        raise ValueError('a target has a trapped state')
    return d


def synthesize(graph,rule,orders,targets,tables):
    levels = [distances(graph,table) for table in tables]
    left = [set(range(graph.size)).difference(graph.goals) for _ in targets]
    script = []
    log = []
    while any(left):
        key = min((d[i],t,i) for t,(group,d) in enumerate(zip(left,levels)) for i in group)
        steps,t,i = key
        d = levels[t]
        start = label(graph.n,i)
        earlier = sum(map(len,left))
        for _ in range(steps):
            k = next(k for k,edge in enumerate(tables[t]) if d[edge[i]]==d[i]-1)
            script.append(k)
            i = tables[t][k][i]
            for j,group in enumerate(left):
                move = tables[j][k]
                left[j] = {move[v] for v in group if levels[j][move[v]]>0}
        after = sum(map(len,left))
        if d[i]!=0 or after>=earlier:
            raise ValueError('no progress')
        log.append(csv(graph.n,rule,len(log)+1,targets[t],start,steps,len(script),
                       earlier,after,'/'.join(str(len(v)) for v in left)))
    return tuple(script),log


def replay(graph,table,tape):
    # Keep multiplicities and the first source of each group of merged states.
    states = {i:(1,i) for i in range(graph.size)}
    for i in graph.goals:
        del states[i]
    for k in tape:
        op = table[k]
        nxt = {}
        for i,(count,first) in states.items():
            j = op[i]
            a,b = nxt.get(j,(0,first))
            nxt[j] = (a+count,min(b,first))
        for i in graph.goals:
            nxt.pop(i,None)
        states = nxt
        if not states:
            break
    if not states:
        return 0,'',''
    origin,end = min((j,i) for i,(_,j) in states.items())
    return graph.n*sum(count for count,_ in states.values()),label(graph.n,origin),label(graph.n,end)


def experiment(data,verbose=False):
    tapes = ['n,cea,orders,rounds,segments,sequence']
    logs = ['n,cea,part,target,relative_start,steps,end_round,before,after,per_target']
    tests = ['n,cea,case,target,rounds,initial,unfinished,relative_first,relative_end']
    for n in (2,3,4):
        graph = Relative(n)
        targets = choices(n)[1]
        for rule,orders in selected(data,n):
            graph.configure(rule)
            tables = target_tables(graph,orders,targets)
            script,log = synthesize(graph,rule,orders,targets,tables)
            logs.extend(log)
            sequence = '/'.join(orders[k] for k in script)
            tapes.append(csv(n,rule,'+'.join(orders),len(script),len(log),sequence))
            if verbose:
                print(n,rule,orders,'rounds',len(script),'segments',len(log),flush=True)
            for kind,word in [('given',script),('prefix',script[:-1]),
                              ('sorted',sorted(script)),('no_write',script)]:
                if kind=='no_write':
                    graph.configure('01'+rule[2:])
                    tables = target_tables(graph,orders,targets)
                unfinished = 0
                for t,table in zip(targets,tables):
                    result = replay(graph,table,word)
                    unfinished += result[0]
                    tests.append(csv(n,rule,kind,t,len(word),graph.n*graph.size,*result))
                if kind=='given' and unfinished or kind=='prefix' and not unfinished:
                    raise ValueError('invalid schedule length')
                if verbose:
                    print(kind,unfinished,len(targets)*graph.n*graph.size,flush=True)
    return {'tapes':tapes,'segments':logs,'controls':tests}


if __name__=='__main__':
    from pathlib import Path
    data = {'counts':Path('counts.csv').read_text().splitlines()}
    for stem,rows in experiment(data,True).items():
        Path(stem+'.csv').write_text('\n'.join(rows)+'\n')
