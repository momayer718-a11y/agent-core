"""A finite-grid equivalence and a different harvest with identical visible successors."""
from . import book, check, world
from .surface import require

OTHER='y>=6 or y==1 and x<5 or 2<y<6 and x==(8-2*y)%9'
SHORT='y>=6 or y==1 and x<5 or x==0 and y==4 or x==7 and y==5'


def compare(h):
    r=h['32-F0']
    e=r['info']['end']
    require(e=='y>=6 or y==1 and x<5 or 2*x==9*y*y-67*y+124' and not r['tests'],'source changed')
    a,b,c,d=[check.independent(x,r['view']) for x in (e,e.split(' or 2*')[0],OTHER,SHORT)]
    require(a['picks']==c['picks'] and not check.compare(e,OTHER)['extended'],'finite equality')
    require(set(a['picks'])-set(b['picks'])=={32,40,57} and (a['n'],b['n'])==(18,15),
            'unexpected quadratic contribution')
    require(set(a['picks'])^set(d['picks'])=={32} and d['n']==17,'wrong single deletion')
    for trial in (a,b,c,d):
        changed=[]
        for arm in 'PDSR':
            case=book.CASES[world.key(31,1,arm)]
            original=world.view(case,a['picks'])
            altered=world.view(case,trial['picks'])
            require(altered==check.rebuild(case,trial['picks']),'different crop')
            changed.append(len(set(original['fruit'])-set(altered['fruit'])))
        require(changed==([2,2,0,0] if trial is b else [0]*4),'unexpected effect')
        yield trial['expr'],len(trial['picks']),trial['n'],changed


if __name__=='__main__':
    for row in compare(book.replay(strict=False)):
        print(*row)
