"""Diagnose interpreter-specific replay differences. This does not relax host.audit()."""
from contextlib import closing
import json
import math
from pathlib import Path
import sys

from . import host,raw
from .panel import dump,require,step


def differences(saved,computed):
    if isinstance(saved,list):
        require(isinstance(computed,list),'shape')
        for x,y in zip(saved,computed,strict=True):
            yield from differences(x,y)
        return
    if saved!=computed:
        require(isinstance(saved,float) and isinstance(computed,float),'integer mismatch')
        require(math.isfinite(saved) and math.isfinite(computed),'non-finite mismatch')
        yield abs(saved-computed),math.nextafter(saved,computed)==computed


def check(base,through=12):
    independent=raw.read(base,through)
    changes=[]
    commands=0
    with closing(host.connect(base)) as db:
        for token,desk,tick,arm,view,initial,final,answer in db.execute(
                 'select token,room,tick,arm,view,initial,desk,answer from calls where tick<=?',(through,)):
            state=json.loads(initial)
            value=None
            v=json.loads(view)
            for num,(cmd,reply,detail) in enumerate(db.execute(
                    'select cmd,reply,detail from ops where token=? order by seq',(token,)),1):
                state,msg,value,meta=step(v,state,json.loads(cmd))
                commands+=1
                require(dump(meta)==detail,'different action type or dependency')
                if msg!=reply:
                    require(meta['action']=='calc','a non-trial reply differs')
                    delta=list(differences(json.loads(reply),json.loads(msg)))
                    changes.append(dict(desk=desk+1,time=tick+1,arm=arm,order=num,cells=len(delta),
                                        maximum=max((d for d,one in delta),default=0),
                                        one_step=all(one for d,one in delta)))
            require(dump(state)==final and dump(value)==answer,'changed desk or answer')
    return dict(interpreter=sys.version.split()[0],independent_count=independent['count'],commands=commands,
                reply_differences=changes,desk_or_answer_mismatches=0)


def compare_report(root,geometry,previous,strict_report):
    """After a strict audit in the original runtime, compare every derived number."""
    from . import observe,verify
    result=check(root/'study')
    data=observe.gather(root/'study')
    summary=dict(activity=observe.flows(data),scores=observe.quality(data))
    result2=verify.analyse(root,geometry,previous,summary)
    original=json.loads(strict_report.read_text())
    require(json.loads(dump(result2))==original,'interpreter-dependent report')
    return dict(result,same_derived_report=True)


if __name__=='__main__':
    if len(sys.argv)==5:
        result=compare_report(*(Path(s).resolve() for s in sys.argv[1:]))
    else:
        result=check(Path(sys.argv[1]).resolve(),int(sys.argv[2]) if len(sys.argv)>2 else 12)
    print(json.dumps(result,indent=2,sort_keys=True))
