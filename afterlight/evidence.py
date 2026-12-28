"""Run only by the local custodian. Return audited aggregate data, never a raw receipt."""
from pathlib import Path
from loam.station import read
from .surface import require
from . import review,history,publication,timing,world as w,audit
from .relay import history as rh,publication as rp,time_review as rt,audit as ra
from .prism import history as ph,publication as pp,timing as pt,audit as pa


def delivery(root,summary):
    a=read(root/'audit'/'deliveryone.json')
    require(a==read(root/'audit'/'deliverytwo.json'),'different host instructions')
    require(len(a)==1 and a[0]['marker']=='create_thread' and a[0]['status']=='completed' and
            a[0]['lists']==summary['host']['lists'],'dispatch mismatch')
    return dict(checks=2,original_messages=len(a),resumes=len(a)-1)


def run(roots):
    a=len(roots)
    require(a in (1,2,3,4),'need chronological list of roots')
    root=Path(roots[-1])
    diagnostic=a==3
    original=ra if a==4 else pa if diagnostic else audit
    try:
        result=original.one(root,second='two',complete=True)
        deviations=[]
    except ValueError as error:
        if a!=1 or str(error)!="unreconciled [('02-09-S', ['failure'])]":
            raise
        result=review.one(root,second='two',complete=True)
        deviations=[dict(id='02-09-S',kind='duplicated file name',calls=1)]
    require(not result['scope_exceptions'],'nonempty tool report')
    require(result['activity']['visits']==result['host']['started']==result['host']['returned']
            ==result['visits_without_extra_tools']==(162 if a==4 else 54 if diagnostic else w.SIZE[a]),'coverage')
    delivered=delivery(root,result)
    if a==4:
        receipts=rp.check(root,rh.verify())
        elapsed=rt.check(roots)
    elif diagnostic:
        receipts=pp.check(root,ph.verify())
        elapsed=pt.check(roots)
    else:
        until=2 if a==2 or any((w.HERE/'second').glob('0*.md')) else 1
        receipts=publication.check(root,history.verify(until))
        elapsed=timing.check(roots)
    return dict(group=a,receipt=result,delivery=delivered,strict_calls=not deviations,
                technical=deviations,publication=receipts,cumulative=elapsed)
