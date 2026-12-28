"""Check cross-study statements from released events, without the host simulators."""
import sys
from pathlib import Path
import json
from collections import Counter
from attendance import HERE, collect, rows, csv_rows, load, require, replay


def studies(root):
    data = collect(root)
    roster = replay(data, load(root / 'ACCESS.json'))
    step, road, board, tank, jobs = data
    # The same motor actions may have different returns.
    k, m = [step['82' + arm] for arm in 'KM']
    require(k['body'] == m['body'] and k['path'] == m['path'] and
            len(k['path']) == 11 and k['x'] == m['x'] == -5, '07 motor pair')
    same_side = [k['yield_end'], m['yield_end']]
    require(same_side == [29,36], '07 gain')
    changed = Counter()
    for case,policy,seed,axes in rows(root / 'lab07/moves.jsonl'):
        if case == 'forced' and policy == 'slope' and axes['T'] != axes['C']:
            changed[next(i for i,(a,b) in enumerate(zip(axes['T'],axes['C']),1) if a != b)] += 1
    require(changed == {7:24}, '07 first divergence')
    r = {v['cell']:v for v in road}
    require(len(r) == 16, '08 cells')
    costs = Counter()
    for seed in ['31','72']:
        for mark in ['F','N']:
            first = r[seed+mark]
            require(first['path'] == 'TOO' and first['both'] == r[seed+'N']['both'], '08 first generation')
            w,b,d = [r[seed+mark+arm] for arm in 'WBD']
            require(w['path'] == b['path'] == d['path'] == 'OOO', '08 path')
            require(w['cost'] == d['cost'] and w['both'] == d['both'], '08 equal state')
            costs[tuple(sum(v['cost']) for v in [w,b,d])] += 1
    require(costs == {(12,18,12):4}, '08 costs')
    # Action sequences and histories can come apart in both directions.
    hist = {}
    for i in range(0,len(board),2):
        a,b = board[i:i+2]
        require((a['order'],b['order']) == ('1','2') and a['board'] == b['board'] and
                a['seed'] == b['seed'], '09 pair')
        if a['board'] == 'shared':
            require(a['seal'] == b['read'], '09 receipt')
            hist[a['seed']] = [a['read'],b['read'],b['flip'],b['seal']]
    require(hist['23'] == ['1010','1110','2','1010'] and hist['37'] ==
            ['0110','1110','2','1010'], '09 ancestry')
    lock = load(root / 'lab09/lock.json')
    out = load(root / 'lab09/outputs.json')
    require(len(out)==32 and len(lock['train'])==4, '09 split')
    def mistake(i, name, line):
        predicted = sum(int(t[name][i]) for t in lock['train']) > 2
        return predicted != (line[name][i] != line['base'][i])
    n = sum(mistake(i,name,line) for line in out.values() for name in line if name!='base' for i in (0,1))
    require(n == load(root / 'lab09/scores.json')['errors']['world'] == 87, '09 lookup')
    reverse = [x for x in tank if int(x['generation'])>=3]
    require(len(reverse)==8, '10 reversals')
    for x in reverse:
        t = int(x['target'])
        d0,d1,d2 = [abs(int(x[p])-t) for p in ('start','p1','p2')]
        require(d1>d0 and d2<d1 and {x['a1'],x['a2']}=={'A','B'},'10 move')
    err = [sum(abs(int(v['p2'])-int(v['target'])) for v in reverse if v['reset']==flag) for flag in '01']
    require(err == [8,8], '10 total error')
    states = {}
    for path in ['cross','controls']:
        for v in csv_rows(root / ('lab10/'+path+'.csv')):
            if v['s']=='0' or v['mode']!='reverse': continue
            counts=states.setdefault(v['arm'],[0,0,0])
            for i,z in enumerate([1,int(v['dead']),int(v['end'])]):counts[i]+=z
    require(states['live']==[120,120,0] and states['slow']==[120,0,0] and
            states['empty']==[120,0,120], '10 dead and functional')
    handoffs={(v['mode'],v['initial']):v for v in jobs}
    require(len(handoffs)==24, '11 duplicates')
    for i in [0,1]:
        get=lambda m: handoffs[(m,i)]['actions']
        require(get('minimal')==get('none'), '11 missing material')
        require(['lookup','denied'] in get('blind') and
                get('blind')[-1][0].endswith(':unknown'), '11 stopped')
    require(sum(len(j['ledger'])==1 for j in jobs)==23, '11 independent final count')
    return {'attendance':roster,'same_walk_yields':same_side,'path_changes_by_step':dict(changed),
            'road_costs_each_pair':list(next(iter(costs))),'board_witnesses':hist,
            'lookup_errors':n,'reverse_error_by_reset':err,'reversed_total_dead_stable':states,
            'handovers':len(jobs),'lookups_denied':sum(['lookup','denied'] in j['actions'] for j in jobs)}


def engineering(base):
    # These lab materials live on the release branch.
    attempts = load(base / 'application/expected.json')['crash']
    require(attempts['invented']['effect']==0 and attempts['invented']['cache']==99,'E1')
    labels = load(base / 'shadow/truth.json')
    control = sum((load(base / 'shadow' / (tag+'.json'))['rows'] for tag in 'CSHT'),[])
    require(len(control)==len(labels)==len(set(o['case'] for o in control))==31,'E2 suite')
    table = Counter((labels[x['case']]=='一次有效', x['advice']=='use') for x in control)
    matrix = [table[p] for p in [(True,True),(True,False),(False,True),(False,False)]]
    require(matrix==[4,10,1,16],'E2 matrix')
    decisions = sum((rows(base / 'transfer' / ('b'+str(i)+'.jsonl')) for i in range(1,9)),[])
    result = {tuple(v['cell']):v['report'][0] for v in decisions}
    require(len(result)==len(decisions)==32,'E3 sample')
    require(all(v['actions']==['打开','查阅','封存'] and v['returned'] for v in decisions),'E3 visits')
    require(all(result[d,l,0,n]=='未决' and result[d,l,1,n]==str(n)
                for d in range(4) for l in (0,1) for n in (1,2)),'E3 paired outcomes')
    return {'unsupported_cached_value':99,'valid_use_valid_stop_invalid_use_invalid_stop':matrix,
            'transfer_decisions':dict(Counter(result.values()))}


if __name__ == '__main__':
    print(json.dumps(studies(HERE), ensure_ascii=False,indent=2))
    extra=Path(sys.argv[1]) if len(sys.argv)>1 else HERE
    if (extra / 'application/expected.json').is_file():
        print(json.dumps(engineering(extra),ensure_ascii=False,indent=2))
    else:
        print('Five studies checked. Engineering materials are published on main.')
