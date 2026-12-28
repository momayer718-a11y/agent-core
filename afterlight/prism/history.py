"""Freeze the instrument before any order intervention. Check the entire first two groups."""
from . import world as w,pages
from .. import history as main
from ..surface import require

ROOT=main.PREFIX+'prism/'
STABLE={'PLAN.md','__init__.py','station.py','audit.py','pages.py','verify.py','world.py',
        'orders.json','metrics.py','test_prism.py','history.py','publication.py','timing.py'}


def verify():
    primary=main.verify()
    head=main.git('rev-parse','HEAD').strip()
    changes=main.log(head)
    index=ROOT+'visits/README.md'
    timeline=list(changes)
    adds=[key for key,files in changes.items() if 'A\t'+index in files]
    require(len(adds)==1,'missing initial index')
    frozen=adds[0]
    identity=[key for key,files in changes.items()
              if 'A\tfieldnotes/423-order-intervention.md' in files]
    require(len(identity)==1 and timeline.index(identity[0])<timeline.index(frozen),'prior proposal')
    for f in STABLE:
        edits=[(key,op) for key,files in changes.items() for op in files if op.split('\t')[-1]==ROOT+f]
        require(edits==[(frozen,'A\t'+ROOT+f)],'changed diagnostic '+f)
    hits=[key for key,files in changes.items() if key!=frozen and
          any(item.split('\t')[1].startswith(ROOT+'visits/') for item in files)]
    require(len(hits)==54 and timeline.index(hits[0])>max(timeline.index(primary[2][-1]),
            timeline.index(frozen)),'diagnostic ran early')
    h=pages.replay(1)
    req={frozen+':'+index:pages.index(1,{})}
    part={}
    for sha,r in zip(hits,sorted(h.values(),key=lambda r:r['info']['seq']),strict=True):
        k=r['case']['id']
        part[k]=r
        file=ROOT+'visits/'+k+'.md'
        require(sorted(changes[sha])==['A\t'+file,'M\t'+index],'unexpected history')
        req[sha+':'+file]=pages.page(r)
        req[sha+':'+index]=pages.index(1,part)
    main.blobs(req)
    return {1:hits}


if __name__=='__main__':
    print('verified diagnostic visits',len(verify()[1]))
