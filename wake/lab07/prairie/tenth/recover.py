"""Rebuild the three starting tables from the finite experiment definition."""
from itertools import product
from bed import Bed,BETA,cycle,pack,read,encode,tsv
from cohort import tags,convert,reachable
from census import EDGES,END,run_cell

GRID = 'H q chain slow wear bases admit cuts takes missed held delayed loss gone flicker hard'
LINE = 'H q chain slow wear j l t cut phase before first stable joint main'
SEED = 'trial order H q chain slow wear j l t cut phase before pre normal wet actual'


def prehistory(e):
    Bed.choose.cache_clear()
    Bed.step.cache_clear()
    b = Bed(*convert(e))
    pre = b.roll((b.max,)*6,True)
    normal = b.roll(cycle(pre)[int(e['cut'])])
    h = cycle(normal)[int(e['phase'])]
    assert b.promise(normal) and pack(h)==e['before']
    return b,pre,normal,b.roll(b.day(h,True))


def seeds():
    result = []
    for e in read('lineage.tsv'):
        if e['main']=='1':
            b,pre,norm,tr = prehistory(e)
            tags(b,tr,pre,norm,e)
            if any(z[4] for z in tr.states):
                continue
            result.append(('ABCDE'[len(result)],b.order,*tuple(e.values())[:11],
                           encode(pre),encode(norm),pack(tr.states[0]),encode(tr)))
    assert len(result)==5
    return {'seed.tsv':tsv(SEED,result)}


def full(progress=None):
    cells,cohort = [],[]
    for h,q in product(range(2,6),range(3,7)):
        for i,slow,d in product(END,EDGES,(1,2)):
            census,rows = run_cell(h,q,i,slow,d)
            cells.append(census)
            for event in rows:
                e = dict(zip(LINE.split(),event))
                b,pre,normal,w = prehistory(e)
                old = set(pre.moves+normal.moves)-{'-'}
                z = w.states[0]
                menu = set(b.price(z))
                fresh = set(w.moves[:e['first']-1])-old-{'-'}
                live_old = old & menu
                isolated = (tuple(v if n in BETA[m] else 0 for n,v in enumerate(z))
                            for m in live_old)
                joint = bool(fresh and live_old and not reachable(b,z,old) and
                             not any(reachable(b,s,BETA) for s in isolated))
                cohort.append((*event,int(joint),int(joint and menu=={'I'})))
        if progress:
            progress(h,q,len(cohort))
    assert len(cells)==18432 and len(cohort)==48555
    return {'grid.tsv':tsv(GRID,cells),'lineage.tsv':tsv(LINE,cohort)}
