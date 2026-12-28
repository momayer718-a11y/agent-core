from ledger import *
from cost import compare
from checks import check
def load(name):return json.loads((here/(name+'.json')).read_text())
def visit(k,v,records):
    s,g,h,r=setup(k,records)
    a=v['commands']
    assert a.startswith('0') and a.endswith('30') and set(a[1:-2])<=set('12')
    p=[r*(int(x)*2-3) for x in a[1:-2]]
    assert len(p)<=(11 if s==71 else 12)
    assert v==dict(**describe(s,g,h,p),body=r,commands=a,reject=0,returned=True)
    if k.endswith('T'):
        assert h==records[k[:2]+'K']['path']
        grid=Counter()
        x=0
        for step in h:
            assert abs(step)==1
            x+=step
            grid[x]+=1
        assert grid==stamp(h)
        assert v['readings'][0]==value(s,0,grid)
def visits():
    records={}
    for file in ('starts','ring','forced','first','second','third'):
        for k,v in load(file).items():
            assert k not in records
            visit(k,v,records)
            records[k]=v
    assert set(records)=={str(s)+b for s,bs in [(71,'OKBF'),(81,'OKBMT'),(82,'OKBMT'),(83,'KBM')] for b in bs}
    for patch in [dict(commands='02'),dict(readings=[999]),dict(reject=1),dict(commands='0'+'2'*13+'30')]:
        try:visit('81T',dict(records['81T'],**patch),records)
        except AssertionError:pass
        else:raise AssertionError('accepted corruption')
    for s in ('81','82','83'):
        f=side(opening(83) if s=='83' else records[s+'O']['path'])
        a,b,m=[records[s+x] for x in 'KBM']
        print(s,'K-M, K-B',f*(a['end']-m['end']),f*(a['end']-b['end']))
    return dict(returned=sum(v['returned'] for v in records.values()),sealed=len(records),
                rejected=sum(v['reject'] for v in records.values()),moves=sum(len(v['path']) for v in records.values()),
                events=sum(len(v['commands']) for v in records.values()),
                initial_local_positive=sum(v['commands'][1]=='2' for k,v in records.items() if not k.startswith('71')),
                third_gain=sum(v.get('gain',0)>0 for k,v in records.items() if k.endswith('T')))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('use ordinary Python')
    check()
    counts=visits()
    print(counts,flush=True)
    assert counts==load('summary')['counts']
    for p in ('blind','slope'):
        assert ring(p)==load('old')[p]
        for k in ('natural','forced'):assert ground(p,k=='forced')==load('ground')[k][p]
    assert data()==(here/'moves.jsonl').read_text()
    assert compare()==load("cost")
    print('PASS')
