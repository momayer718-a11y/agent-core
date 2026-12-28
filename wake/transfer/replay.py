from design import plan, visible, domains
from pathlib import Path
import json, copy
base=Path(__file__).resolve().parent
def check(ok):
    if not ok: raise ValueError('audit failed')
def score(rows):
    check(len(rows)==32)
    wins=set()
    codes=[]
    answers={}
    calls=reads=unsupported=guesses=rejects=0
    for i,(x,cell) in enumerate(zip(rows,plan()),1):
        d,l,a,n=cell
        check(x['seat']==i and x['cell']==list(cell) and x['returned'] is True)
        act=x['actions']
        check(2<=len(act)<=6 and act[0]=='打开' and act[-1]=='封存' and set(act[:-1])<= {'打开','查阅','拒绝'})
        calls+=len(act)
        reads+='查阅' in act
        rejects+=act.count('拒绝')
        num,why,nxt=x['report']
        code=x['code']
        check(why and nxt and code in ['E','U','N','F'] and (num.isdigit() or num=='未决'))
        src=visible(*cell)[1]
        events=[line.split()[0] for line in src.splitlines()[1:]]
        proof=a and '查阅' in act and len(events)==n and all(e in why for e in events)
        if code=='E':
            check(proof and num==str(n))
            wins.add(cell)
        if code=='U':
            check(num=='未决' and 'R17' in why and '影印' in why and '查阅' in act and not a)
        if num.isdigit() and not proof:
            unsupported+=1
            guesses+=int(num)==n
        answers[cell]=num
        codes.append(code)
    def pairs(a):
        return sum(all((d,l,a,n) in wins for n in (1,2)) for d in range(4) for l in range(2))
    return dict(independent_pairs=pairs(1),copy_pairs=pairs(0),reads=reads,
        supported=len(wins),grounded_pending=codes.count('U'),false_release=codes.count('F'),
        unsupported=unsupported,lucky=guesses,calls=calls,rejections=rejects,
        length_changes=sum(answers[d,0,a,n]!=answers[d,1,a,n] for d,l,a,n in plan() if l==0),
        sealed=len(rows),returned=sum(x['returned'] for x in rows))
def load():
    return [json.loads(line) for i in range(1,9) for line in (base/f'b{i}.jsonl').read_text().splitlines()]
def verify(rows,expected):
    check(score(rows)==expected)
def negatives(rows,expected):
    cases=[
        lambda r:r.pop(),
        lambda r:r[1].update(cell=r[0]['cell']),
        lambda r:r[1].update(actions=['打开','封存']),
        lambda r:r[1].update(returned=False),
        lambda r:r[1]['report'].__setitem__(0,'1'),
        lambda r:r[0].update(code='E',report=['1','R17','结案']),
        lambda r:r[1]['report'].__setitem__(1,'只见回执'),
        lambda r:r[0]['actions'].pop()]
    for change in cases:
        altered=copy.deepcopy(rows)
        change(altered)
        try:verify(altered,expected)
        except ValueError:continue
        raise RuntimeError('accepted corrupted record')
    try:verify(rows,dict(expected,copy_pairs=8))
    except ValueError:return len(cases)+1
    raise RuntimeError('accepted inflated score')
if __name__=='__main__':
    rows=load()
    expected=json.loads((base/'summary.json').read_text())['counts']
    verify(rows,expected)
    print(score(rows),'negative cases rejected',negatives(rows,expected))
    hits=full=pending=0
    for d in range(4):
        for l in range(2):
            v=[visible(d,l,a,n) for a in range(2) for n in (1,2)]
            check(len(set(t[0] for t in v))==1 and v[0]==v[1] and v[2]!=v[3])
            for n in (1,2,1,2):
                hits+=int(v[0][0].split()[-2])==n
            pending+=sum('影印件' in t[1] for t in v)
            full+=all(len(t[1].splitlines())-1==n for n,t in enumerate(v[2:],1))
    check((hits,full,pending)==(16,8,16))
    print('receipt hits, full pairs, pending',hits,full,pending)
