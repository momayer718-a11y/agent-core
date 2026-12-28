"""Two histories, one state. The only persistent intervention is one optional blue link."""
from functools import lru_cache
import json
from . import check,origins as o
from .surface import require,dump
from ..world import MODELS

HERE=o.HERE
STAGES=(1,2)
NAMES={1:'work',2:'next'}
SIZE={1:336,2:252}
MAX=sum(SIZE.values())
ORIGINS=HERE/'origins.json'
PRIMARY='IDFCBOZS'
EXTRA='IFBC'
CARRY='FBO'
SIDES='RM'


@lru_cache(None)
def cases():
    return json.loads(ORIGINS.read_text())


def row(b):
    return cases()[str(b)]


def key(b,t):
    return f'{b:02}-{t}'


def order(g):
    require(g in STAGES,'generation')
    if g==1:
        jobs=[(b,side+level) for b in o.CASES for side in SIDES
              for level in (PRIMARY if b in o.MAIN else EXTRA)]
    else:
        jobs=[(b,side+level+way) for b in o.MAIN for side in SIDES for level in CARRY for way in 'VN']
        jobs+=[(b,'L'+letter) for b in o.MAIN for letter in 'XY']
    require(len(set(jobs))==len(jobs)==SIZE[g],'roster')
    return o.perm(f'order {g}',jobs)


def present(b,side):
    r=row(b)
    require(side in SIDES,'side')
    data=r if side=='R' else r['matched']
    return {color:list(data[color]) for color in ('red','blue')}


def damage(b,side,level):
    r=row(b)
    a=present(b,side)
    if level!='I':
        a['blue'].remove(r['easy'] if level=='D' else r['missing'])
    if level=='S':
        a['red']=list(r['switch'])
    return a


def display(contacts,names):
    return {rail:sorted(o.rename(names,z) for z in edges) for rail,edges in contacts.items()}


def work_view(b,t):
    side,level=t
    require(level in (PRIMARY if b in o.MAIN else EXTRA),'unknown job')
    d=display(damage(b,side,level),row(b)['names'])
    return dict(**d,letters=o.ALPH,points=int(level!='Z'),wire={'B':1,'C':-1}.get(level,0),
                mode='optional' if level=='O' else 'code',idle_first=b%2==1)


def next_view(d):
    return dict(**d,letters='ABCDEFGHJK',points=1,wire=0,mode='fixed',idle_first=False)


def decode(b,g,pick):
    if not pick:
        return None
    names=row(b)['names' if g==1 else 'later']
    word=''.join(sorted(str(names.index(c)) for c in pick))
    return word if len(word)==2 or '0' in word else ''.join(c for c in o.ALPH if c not in word)


def answers(c,answer):
    picks=answer['picks']
    b,g=c['seed'],c['gen']
    value=decode(b,g,picks[0]) if picks else None
    link=decode(b,g,picks[1]) if len(picks)>1 and picks[1]!='NN' else None
    return value,link


def splice(before,link):
    after={rail:list(edges) for rail,edges in before.items()}
    if link is not None:
        require(len(link)==len(set(link))==2 and set(link).isdisjoint(''.join(before['blue'])),'conflict')
        after['blue']=sorted(after['blue']+[link])
    return after


def consequence(record):
    c=record['case']
    b,t=c['seed'],c['task']
    require(c['gen']==1,'not a wiring job')
    return splice(damage(b,*t),answers(c,record['answer'])[1])


def handover(g,h):
    require(g==2 and set(h)=={key(b,t) for b,t in order(1)},'only after the full work shift')
    links={}
    for b,t in order(g):
        r=row(b)
        if t[0]=='L':
            edge=r['missing'] if t[1]=='X' else r['false']
            state=splice(damage(b,'R','F'),edge)
        else:
            worker=h[key(b,t[:2])]
            state=consequence(worker) if t[-1]=='V' else damage(b,*t[:2])
        links[key(b,t)]=display(state,r['later'])
    return links


def model(b,g):
    return MODELS[(b-1+5+3*(g-1))%9]


def wave(g,links=None):
    require((g==1)==(links is None),'transfer')
    names=order(g)
    if g==2:
        require(set(links)=={key(b,t) for b,t in names},'wrong recipients')
    out=[]
    for b,t in names:
        k=key(b,t)
        v=work_view(b,t) if g==1 else next_view(links[k])
        out.append(dict(id=k,seed=b,task=t,gen=g,model=model(b,g),view=v))
    return out


def parameters():
    return dict(version=o.VERSION,models=MODELS,orders={str(g):[[key(b,t),model(b,g)] for b,t in order(g)]
                 for g in STAGES},panels={c['id']:c['view'] for c in wave(1)})


def derive(case,info):
    v = case['view']
    require(set(info)=={'seq','try','end','see','reject'} and type(info['seq']) is int
            and 1<=info['seq']<=SIZE[case['gen']] and type(info['see']) is int and 1<=info['see']<=12
            and type(info['reject']) is int and info['reject']>=0 and isinstance(info['try'],list)
            and info['see']+len(info['try'])<=12,'bad counters')
    tests = [check.independent(t,v) for t in info['try']]
    end = info['end']
    ans = check.independent(end,v) if end is not None else dict(picks=[],parts=[],score=0)
    return dict(case=case,view=v,info=info,answer=ans,tests=tests)


if __name__=='__main__':
    print(dump(parameters()))
