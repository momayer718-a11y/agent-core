"""Produce a self-contained file. The reader never opens the model or an original gate."""
from . import world as w,pages,anchor,recognition
from .prism import pages as pp
from .relay import pages as rp,world as rw
from .surface import dump,require


def data(h):
    clocks={}
    shifts={}
    records={}
    for key,r in sorted(h.items()):
        c=r['case']
        b,g=c['seed'],c['gen']
        d=2 if b>54 else w.body(g)
        clk=f'{b}-{d}'
        if clk not in clocks:
            clocks[clk]=[7*j+e for j,e in w.steps(b,d)]
        if b not in shifts:
            shifts[b]={arm:''.join(str(w.transmit(b,x,arm)) for x in w.ACTIONS) for arm in 'DS'}
        t=r['answer']['parts']
        actual=rw.consequence(r) if b>54 else w.consequence(r)
        view=c['view']
        peak=max(view['dust'])
        ids=[] if d==1 else [t for t in view['sight'] if view['dust'][t]==peak]
        file=('relay/visits' if b>54 else 'prism/visits' if b>36 else 'first' if b<=18 else 'second')+'/'+key+'.md'
        records[key]=dict(b=b,d=d,phase=w.phase(g),arm=c['task'],e=c['incident'],word=r['info']['end'],
                          t=t[0] if t else None,received=actual,model=c['model'],peaks=ids,
                          score=r['answer']['score'],file=file,
                          previews=[[v['expr'],v['parts'][0],v['score']] for v in r['tests']])
    return dict(questions=anchor.questions()["questions"],names=recognition.observed()["valid"],
                clocks=clocks,routes=shifts,profiles=w.ROWS,records=records)


def html(h):
    raw=(w.HERE/'lens.template').read_text()
    require(raw.count('@@PUBLIC@@')==1,'invalid template')
    payload=dump(data(h))
    require('<' not in payload and '&' not in payload,'unexpected content')
    return raw.replace('@@PUBLIC@@',payload)


def render():
    return html(pages.replay(1)|pages.replay(2)|pp.replay(1)|rp.replay(1))


if __name__=='__main__':
    print(render(),end='')
