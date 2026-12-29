"""Independent searches, one order set per traversal, plus a schedule certificate."""
from csv import DictReader
from itertools import combinations

from audit_rules import Board, check, flipped, line, reverse, wave


def first_bad(board,parents,menu):
    """Reverse flood, keeping both memory names for canonical first failures."""
    todo = board.goals.copy()
    found = bytearray(board.size)
    for z in todo:
        found[z] = 1
    left = parents[menu[0]]
    right = parents[menu[-1]] if len(menu)>1 else [()]*board.size
    for z in todo:
        for i in left[z]:
            if not found[i]:
                found[i] = 1
                todo.append(i)
        for i in right[z]:
            if not found[i]:
                found[i] = 1
                todo.append(i)
    if len(todo)==board.size:
        return ('','')
    return tuple(next(board.labels[i] for i in board.order if not found[i^b])
                 for b in (0,1))


def renamed(board,t):
    return str.maketrans(board.names[0],t)


def inspect(board,candidates,targets):
    n = board.n
    rows,subtotal,passed = [],[],{}
    menus = [subset for k in (1,2) for subset in combinations(board.names,k)]
    # For each relabeling map *all* physical orders, then index by order set.
    renamings = [{w:w.translate(renamed(board,t)) for w in board.names} for t in targets]
    aliases = {m:[tuple(sorted(table[w] for w in m)) for table in renamings] for m in menus}
    for rule in candidates:
        other = flipped(rule)
        check(other in candidates,'asymmetric rule set')
        if other<rule:
            continue
        parents = {w:tuple(map(tuple,reverse([col]))) for w,col in board.rounds(rule).items()}
        bad = {m:first_bad(board,parents,m) for m in menus}
        del parents
        for flip,code in enumerate([rule] if other==rule else [rule,other]):
            good = passed[code] = []
            for k in (1,2):
                accepted = []
                count = known = 0
                for m in menus:
                    if len(m)!=k:
                        continue
                    count += 1
                    failure = bad[m][flip]
                    known += not failure
                    successes = sum(bad[a][flip]=='' for a in aliases[m])
                    ok = successes==len(targets)
                    rows.append(line(n,code,k,'+'.join(m),int(not failure),failure,
                                     successes,len(targets),int(ok)))
                    if ok:
                        accepted.append(m)
                good.extend(accepted)
                best = '+'.join(accepted[0]) if accepted else ''
                subtotal.append(line(n,code,k,count,known,len(accepted),best))
    print('Independent order-set searches:',n,len(rows),flush=True)
    return rows,subtotal,passed


def certificate(board,targets,rule,menu,data):
    """Check each choice, tie, transition, and set size in the published certificate."""
    n = board.n
    def records(table):
        return [r for r in DictReader(data[table]) if (r['n'],r['cea'])==(str(n),rule)]
    tape, = records('tapes')
    logs = records('segments')
    seq = tape['sequence'].split('/')
    check(tape['orders']=='+'.join(menu) and set(seq)<=set(menu),'chosen orders')
    check(len(logs)==int(tape['segments']) and len(seq)==int(tape['rounds']),'lengths')
    cols = board.rounds(rule)
    actions,dist,alive = {},{},{}
    for t in targets:
        moves = actions[t] = {w:cols[w.translate(renamed(board,t))] for w in menu}
        d = dist[t] = wave(reverse(list(moves.values())),board.goals)
        check(min(d)==0,'unreachable state on selected order set')
        alive[t] = set(range(board.size))-set(board.goals)
    used = 0
    for part,row in enumerate(logs,1):
        size = sum(map(len,alive.values()))
        length,t,start,i = min((dist[g][j],g,board.labels[j],j)
                               for g in targets for j in alive[g])
        check(int(row['part'])==part and row['target']==t and row['relative_start']==start
              and int(row['steps'])==length and int(row['before'])==size,'bad segment origin')
        for w in seq[used:used+length]:
            possible = [u for u in menu if dist[t][actions[t][u][i]]<dist[t][i]]
            check(w==min(possible),'not lexicographically first shortest path')
            i = actions[t][w][i]
            for g in targets:
                jump = actions[g][w]
                alive[g] = {jump[j] for j in alive[g]}-set(board.goals)
        used += length
        sizes = [len(alive[g]) for g in targets]
        check(dist[t][i]==0 and sum(sizes)<size and int(row['end_round'])==used
              and int(row['after'])==sum(sizes)
              and list(map(int,row['per_target'].split('/')))==sizes,'bad segment end')
    check(not any(alive.values()) and used==len(seq),'incomplete certificate')
    return len(logs)


def verify(data):
    results,stats = [],[]
    total = cases = 0
    for n in (2,3,4):
        board = Board(n)
        targets = [name for name in board.names if name[0]=='0']
        candidates = [r['cea'] for r in DictReader(data['rounds'])
                      if int(r['n'])==n and r['almost_sure']==r['states']]
        rows,counts,passed = inspect(board,candidates,targets)
        results.extend(rows)
        stats.extend(counts)
        main = '001110'
        best = min((len(m),code,m) for code,options in passed.items() for m in options)
        chosen = min(passed[main],key=lambda m:(len(m),m),default=tuple(board.names))
        picks = [(main,chosen)]
        if len(chosen)==len(board.names) and best[0]<len(chosen):
            picks.append(best[1:])
        for rule,menu in picks:
            cases += 1
            total += certificate(board,targets,rule,menu,data)
    for key,calc in [('menus',results),('counts',stats)]:
        check(sorted(calc)==sorted(data[key][1:]),('different rows',key))
    check(total==len(data['segments'])-1 and cases==len(data['tapes'])-1,'extra tapes or logs')
    print('Checked',len(results),'order sets and',total,'segments across',cases,'tapes.',flush=True)
