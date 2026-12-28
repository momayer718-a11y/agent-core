import csv,json,random,sys
from collections import Counter
from rig import D,run,changed
from learn import learn,ops
def artifact(name,data):
    p=D/name
    if '--record' in sys.argv and not p.exists():
        p.write_text(json.dumps(data,indent=1,ensure_ascii=False)+'\n')
    assert json.loads(p.read_text())==data
def visits():
    count=Counter()
    for k,seed in enumerate((11,23,37,59),1):
        rows=list(csv.DictReader((D/f'visit{k}.csv').open()))
        assert len(rows)==4
        initial=''.join(map(str,random.Random(seed).sample([0,0,1,1],4)))
        for j,r in enumerate(rows):
            shared=(j//2==0)==bool(k%2)
            board='shared' if shared else 'isolated'
            assert (int(r['seed']),r['board'],int(r['order']),r['denials'])==(seed,board,j%2+1,'0')
            x=r['read']
            assert x==(rows[j-1]['seal'] if j%2 and shared else initial)
            a=int(r['flip'])
            assert a in range(5)
            assert ''.join(str(int(v)^(i==a)) for i,v in enumerate(x,1))==r['seal']
            count['sealed']+=1
            if j%2:
                count[board+'_contact']+=int(x!=initial)
                count['undo']+=int(x!=initial and initial==r['seal'])
    return dict(count)
lock=json.loads((D/'lock.json').read_text())
assert lock['train']==[{k:changed(s,k) for k in ops} for s in range(1,5)]
assert learn(lock['train'])==lock['pred']
seeds=range(101,133)
rows={str(s):{k:run(s,k)[0] for k in ['base',*ops]} for s in seeds}
artifact('outputs.json',rows)
truth={k:[changed(s,k) for s in seeds] for k in ops}
def errors(pair):
    return sum(int(bits[i])!=pair[i][1][k] for k in ops for bits in truth[k] for i in range(2))
scores={k:errors(pair) for k,pair in lock['pred'].items()}
n=len(seeds)*len(ops)*2
stats={k:dict(Counter(v)) for k,v in truth.items()}
result=dict(visits=visits(),units=n,changes=stats,errors=scores)
artifact('scores.json',result)
print(result['visits'],n,stats)
for k,v in list(scores.items())[:8]:
    print(k,v,round(100*v/n,3),round(100*v/n+len(lock['pred'][k][0][0]),3))
for size in (5,6):
    vals=[v for k,v in scores.items() if k.startswith(f'r{size}_')]
    print(size,min(vals),sum(vals)/100,max(vals),sum(v<=scores['world' if size==6 else 'group'] for v in vals))
