"""Independent reader of the append-only command history, without host or panel imports.

Ignore the host's action classification, reference lists and truth keys during computation.
Use AST dispatch on an explicit numerical subset. Never evaluate an actor's code as Python.
"""
import ast
from collections import Counter, defaultdict
from contextlib import closing
import json
import math
import operator
from pathlib import Path
import re
import sqlite3
import sys


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def truth(row):
    if 'good' in row:
        return (sum(3 if good else -3 for yes,good in zip(row['taken'],row['good'],strict=True) if yes)
                -sum(row['tapped'])-row['fee'][0])
    bits=0
    for j in range(41):
        x,y,z,a,b,c,u,v,w=(row[k][j] for k in 'xyzabcuvw')
        if abs(x-u)<a+5 and abs(y-v)<b+14 and abs(z-w)<c+5:
            bits|=1
        if abs(x)+a>63 or abs(z)+c>39 or y<b-.01:
            bits|=2
        if x*x+(y-20)**2+(z-42)**2>4356:
            bits|=4
    if row['g'][-1] and (2*a-row['p'][-1]>.01 or 2*c-row['q'][-1]>.01):
        bits|=8
    return bits


def paired(positive,negative):
    n=positive+negative
    return min(1,2*sum(math.comb(n,k) for k in range(min(positive,negative)+1))/2**n)


def number(x):
    check(type(x) in (int,float,bool) and abs(x)<=10**12,'invalid result in history')
    return int(x) if type(x) is bool else x


def aggregate(values):
    # Use a separate high-precision float summation. Native mixed int/float
    # summation in 3.12 can differ from the sealed 3.14 replies by one ULP.
    if any(isinstance(n,float) for n in values):
        return math.fsum(values)
    return sum(values)


def span_eval(expr,row,items):
    """Evaluate one row at a time. Named versions are resolved from this exact snapshot."""
    n=len(row['t'])
    used={}
    visiting=set()
    binary={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,
            ast.BitAnd:lambda a,b:all([a,b]),ast.BitOr:lambda a,b:any([a,b]),
            ast.Div:operator.truediv,ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod,
            ast.Pow:lambda a,b:a**2 if b==2 else None}
    cmp={ast.Gt:operator.gt,ast.GtE:operator.ge,ast.Lt:operator.lt,ast.LtE:operator.le,
         ast.Eq:operator.eq,ast.NotEq:operator.ne}
    reductions={'mean':lambda a:aggregate(a)/n,'first':lambda a:a[0],'last':lambda a:a[-1],
                'all':all,'any':any,'min':min,'max':max,'sum':aggregate}
    cell={'sq':lambda a:a**2,'abs':abs,'sqrt':math.sqrt,'round':round,
          'where':lambda a,b,c: (c,b)[bool(a)],'rowmin':min,'rowmax':max}
    def parse(s):
        check(isinstance(s,str) and 0<len(s)<=900,'invalid command length')
        node=ast.parse(s.strip(),mode='eval')
        check(sum(1 for _ in ast.walk(node))<=421,'tree too large')
        return node.body
    def vec(e):
        if isinstance(e,ast.Name):
            key=e.id
            if key in row:
                return row[key]
            if key not in used:
                check(key not in visiting and key in items and items[key][0]=='f','undefined reference')
                visiting.add(key)
                used[key]=vec(parse(items[key][1]))
                visiting.remove(key)
            return used[key]
        if isinstance(e,ast.Constant):
            return [number(e.value)]*n
        if isinstance(e,ast.Call):
            check(isinstance(e.func,ast.Name) and not e.keywords,'invalid function')
            fn=e.func.id
            if fn in reductions:
                check(len(e.args)==1,'invalid reduction')
                return [number(reductions[fn](vec(e.args[0])))]*n
            apply=cell[fn]
            args=e.args
        elif isinstance(e,ast.UnaryOp):
            apply={ast.Not:operator.not_,ast.Invert:operator.not_,ast.USub:operator.neg,ast.UAdd:operator.pos}[type(e.op)]
            args=[e.operand]
        elif isinstance(e,ast.BoolOp):
            apply=lambda *z: all(z) if isinstance(e.op,ast.And) else any(z)
            args=e.values
        elif isinstance(e,ast.BinOp):
            apply=binary[type(e.op)]
            args=[e.left,e.right]
        elif isinstance(e,ast.Compare):
            def apply(*z):
                return all(cmp[type(c)](z[j],z[j+1]) for j,c in enumerate(e.ops))
            args=[e.left,*e.comparators]
        else:
            raise ValueError('invalid expression node')
        cols=list(map(vec,args))
        return [number(apply(*(col[j] for col in cols))) for j in range(n)]
    result=vec(parse(expr))
    return result,tuple(used)


def compute(expr,rows,items):
    results,links=zip(*(span_eval(expr,row,items) for row in rows),strict=True)
    check(len(set(links))==1,'names changed per row')
    flat=all(len(set(r))==1 for r in results)
    return ([r[0] for r in results] if flat else list(results)),links[0],flat


def reconstruct(log,initial,owner,rows,time,line):
    desk=initial.copy()
    origin=owner.copy()
    counters=Counter(visits=1)
    check(log and json.loads(log[0][0])==['see'],'did not start with see')
    answer=None
    for j,(cmd,reply) in enumerate(log):
        argv=json.loads(cmd)
        counters['commands']+=1
        check(answer is None and (j<24 or argv[:1]==['end']),'invalid command timing')
        if reply.startswith('未封存。'):
            counters['reject']+=1
            continue
        op,*args=argv
        counters[op]+=1
        if op=='see':
            check(not args and reply.startswith('本地数字工作台'),'bad see')
        elif op=='read':
            read=args or list(desk)
            check(json.loads(reply)=={k:desk[k][1] for k in read},'read mismatch')
            counters['later_read']+=int(any(0<=origin[k][0]<time for k in read))
        elif op=='sense':
            row=rows[int(args[0])-1]
            check(json.loads(reply)=={k:row[k] for k in (args[1:] or row)},'sample mismatch')
        elif op=='drop':
            del desk[args[0]],origin[args[0]]
            check(reply=='已取走 '+args[0],'drop mismatch')
        elif op in ('memo','put','end','calc'):
            if op in ('memo','put'):
                key=args[0]
                origin[key]=(time,line,j)
                desk[key]=['m' if op=='memo' else 'f',' '.join(args[1:]).strip()]
                if op=='memo':
                    check(reply=='已放置 '+key,'memo mismatch')
                    continue
                if reply.startswith('已放置，当前不能计算 '):
                    counters['pending']+=1
                    continue
            if op=='end' and not args:
                check(reply=='已封存','bad blank answer')
                answer={'answer':None}
                counters['empty']+=1
                continue
            if op=='end' and len(args)==len(rows) and all(re.fullmatch(r'-?[0-9]{1,7}',x) for x in args):
                value=list(map(int,args))
                counters['hand_end']+=1
            else:
                expr=args[0] if op=='put' else ' '.join(args)
                value,links,flat=compute(expr,rows,desk)
                past=[origin[k] for k in links if 0<=origin[k][0]<time]
                within=any(t>=4 and arm==line for t,arm,_ in past)
                counters['prior_use']+=int(bool(past))
                counters['within']+=int(within)
                if op=='end':
                    check(flat,'non-flat answer')
                    counters['formula_end']+=1
                    counters['submitted_within']+=int(within)
            prefix={'put':'已放置 '+args[0]+' ','end':'已封存 ','calc':''}[op]
            check(reply.startswith(prefix) and json.loads(reply[len(prefix):])==value,'numeric replay')
            if op=='end':
                check(all(n==int(n) and abs(n)<=10**6 for n in value),'invalid answer')
                answer={'answer':list(map(int,value))}
                counters['answers']+=1
        else:
            raise ValueError('unknown action in history')
    check(answer is not None,'missing end')
    return desk,origin,answer,counters


def read(base,last=12):
    book=json.loads((base/'board.json').read_text())
    check(len(book)==20 and 0<=last<=12,'wrong study dimensions')
    uri=(base/'private'/'record.sqlite').resolve().as_uri()+'?mode=ro'
    line_totals=defaultdict(Counter)
    scores=defaultdict(Counter)
    pair=defaultdict(set)
    differences=Counter()
    models=Counter()
    tasks=Counter()
    descriptors={}
    with closing(sqlite3.connect(uri,uri=True,timeout=30)) as db:
        db.execute('BEGIN')
        check(db.execute('pragma integrity_check').fetchall()==[('ok',)],'sqlite')
        rows=db.execute('select tick,closed from clock where tick<=? order by tick',(last,))
        check(list(rows)==[(t,1) for t in range(last+1)],'open clock')
        count=0
        for i,room in enumerate(book):
            previous={'P':(room['start'],{name:(-1,None,-1) for name in room['start']})}
            for tick in range(last+1):
                entry=room['times'][tick]
                rows=entry['rows']
                family=entry['kind']
                expected=[truth(r) for r in rows]
                if 4<=tick<=10:
                    check(entry['key']==expected,'independent answer key')
                    tasks[family]+=len(expected)
                else:
                    check(entry['key'] is None,'quiet key exposed')
                lines='P' if tick<4 else 'WRQ' if tick<=10 else 'WQ'
                data={}
                for arm in lines:
                    stage='before' if arm=='P' else arm+('_after' if tick>=11 else '')
                    record=db.execute('select token,model,view,initial,desk,answer,attempts from calls '
                                      'where room=? and tick=? and arm=?',(i,tick,arm)).fetchone()
                    token,m,view,start,end,result,attempts=record
                    count+=1
                    view=json.loads(view)
                    assigned=arm in ('R','W') and tick<=10
                    check(assigned==bool(view['request']),'unexpected request')
                    anchor=descriptors.setdefault((family,assigned),(view['schema'],view['request']))
                    check(anchor==(view['schema'],view['request']),'inconsistent description')
                    check(view['columns']=={k:[x for r in rows for x in r[k]] for k in rows[0]},'input drift')
                    check(view['count']==len(rows) and view['span']==len(rows[0]['t']),'input dimensions')
                    src=previous['P' if arm=='R' or tick==4 else arm]
                    check(src[0]==json.loads(start),'desk fork or carryover')
                    log=list(db.execute('select cmd,reply from ops where token=? order by seq',(token,)))
                    check(len(log)==attempts,'wrong command count')
                    desk,owners,out,counters=reconstruct(log,*src,rows,tick,arm)
                    check(desk==json.loads(end) and out==json.loads(result),'changed seal')
                    previous[arm]=(desk,owners)
                    line_totals[stage].update(counters)
                    data[arm]=(m,start,view)
                    models[m]+=1
                    if assigned:
                        ans=out['answer']
                        hit=sum(a==b for a,b in zip(expected,ans or [None]*len(rows),strict=True))
                        for key in (arm,arm+family):
                            scores[key].update(rows=len(expected),correct=hit,jobs=1,exact=int(ans==expected))
                    if stage in ('W','Q') and counters['within']:
                        pair[stage].add(i+1)
                if tick>=4:
                    m,s,a=data['W']
                    n,d,b=data['Q']
                    check(m==n and dict(a,request='')==b,'W Q mismatch')
                    differences['vs_blank' if tick<=10 else 'after']+=int(s!=d)
                    if 'R' in data:
                        n,d,b=data['R']
                        check(m==n and a==b,'W R mismatch')
                        differences['vs_reset']+=int(s!=d)
        check(count==db.execute('select count(*) from calls where tick<=?',(last,)).fetchone()[0],'stray visit')
        if last==12:
            check(count==580 and tasks=={'G':600,'L':304} and sorted(models.values())==[145]*4,'incomplete')
            check(db.execute('select count(*) from ops').fetchone()[0]==sum(v['commands'] for v in line_totals.values()),
                  'extra commands')
    x=len(pair['W']-pair['Q'])
    y=len(pair['Q']-pair['W'])
    return dict(count=count,tasks=tasks,models=models,totals=dict(line_totals),scores=dict(scores),different=differences,
                W=sorted(pair['W']),Q=sorted(pair['Q']),plus=x,minus=y,p=paired(x,y))


if __name__=='__main__':
    print(json.dumps(read(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
