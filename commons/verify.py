"""Reconcile both audit paths with the frozen numerical source and local activity receipts."""
import json
from hashlib import sha256
from pathlib import Path
import sys

from contextlib import closing
from . import altered,compare,copies,desktop,echo,edges,host,masks,material,observe,origin,raw,repairs,track,transfer,unasked,union
from .panel import dump,require


def agreement(a,b,other,extras):
    require(a['primary']['two']==other['p'] and a['primary']['plus']==other['plus']
            and a['primary']['minus']==other['minus'],'different sign test')
    for g in ('W','Q'):
        require(a['where'][g]==other[g],'different attribution')
    for g,values in other['totals'].items():
        for k,value in values.items():
            require(value==a['totals'][g][k],'different event count '+g+' '+k)
    for g in 'WR':
        for family in ('G','L',''):
            for k,value in other['scores'][g+family].items():
                require(value==b['by_line'][g][family or 'all'][k],'independent scores differ')
    strict=extras['sensitivity']['all']
    require(strict['paired']==a['primary'],'sensitivity did not reproduce the starting estimate')
    expected={'WR':'vs_reset','WQ':'vs_blank','WQ after':'after'}
    for label,k in expected.items():
        x=extras['pairs'][label]
        require(x['pairs']-x['same_initial']==other['different'][k],'snapshot counts')
    return True


def source(root,geometry,previous):
    host.check_source(root)
    for p in (root/'source/commons').iterdir():
        if p.is_file():
            require(p.read_bytes()==Path(__file__).with_name(p.name).read_bytes(),'source copy changed')
    require((root/'source/conduct.py').read_bytes()==Path(__file__).with_name('conduct.py').read_bytes(),
            'conductor copy changed')
    for tag in ['ANALYSIS','ORIGIN','UNASKED','GHOST','M3','COPY','MASK','UNION','EDGE','ECHO','PATCH','DEVIATION','ALTERED']:
        p=root/'work'/(tag+'.md')
        require(p.read_bytes()==Path(__file__).with_name(p.name).read_bytes(),'observation memo changed')
    # Rebuild from both archives with no write to the previous study, current study or workspace.
    data,ref=material.prepare(geometry,previous)
    for name,obj in (('board',data),('provenance',ref)):
        require((root/'study'/(name+'.json')).read_text()==dump(obj)+'\n','source replay mismatch')
    return {key:{k:ref[key][k] for k in ('rows','unique')} for key in ('geometry','ledger')}


def checkpoint(root):
    """Verify the original, already finished visits across the pause."""
    directory=root/'work/pause-199'
    for line in (directory/'before.sha256').read_text().splitlines():
        h,name=line.split(None,1)
        require(sha256((directory/name).read_bytes()).hexdigest()==h,'pause record')
    data=json.loads((directory/'prefix.json').read_text())
    failed=json.loads((directory/'missing-receipt.json').read_text())
    require(len(data)==199 and failed['seat'] not in data and len(failed['failed'])==5,'recovery checkpoint')
    n=0
    with closing(host.connect(root/'study')) as db:
        for token,expected in data.items():
            k,i,t,g,m,v,initial,final,out,a=db.execute('select * from calls where token=?',(token,)).fetchone()
            log=list(db.execute('select seq,cmd,reply,detail from ops where token=? order by seq',(token,)))
            require(k==token and material.digest([(i,t,g),m,v,initial,final,out,a,log])==expected,
                    'earlier visit changed during recovery')
            n+=len(log)
    require(n==1530,'prefix length')
    return dict(visits=len(data),commands=n,failed_opens=len(failed['failed']))


def resumption(root,folder=None):
    folder=folder or root/'results'
    earlier=root/'work/pause-199'
    pause=json.loads((root/'work/pre-resumption.json').read_text())
    require(pause['prior']==pause['now']==(earlier/'hash').read_text().strip(),'changed while paused')
    seconds=round(pause['second']-pause['first'])
    require(seconds>0,'invalid pause')
    receipt=json.loads((earlier/'missing-receipt.json').read_text())
    prior=json.loads((earlier/'desktop-metadata.json').read_text())['seats']
    meta=json.loads((folder/'desktop-metadata.json').read_text())['seats']
    name=receipt['seat']
    require(meta[name]['id']==receipt['id'] and meta[name]['model']==receipt['model'],'new actor at recovery')
    require(all(meta[k]['id']==row['id'] for k,row in prior.items()),'changed assignment')
    shards=[json.loads(p.read_text()) for p in folder.glob('desktop-commands-*.json')]
    trace,=[s[name] for s in shards if name in s]
    require(trace['turns']>receipt['turns'] and trace['breaks'][receipt['turns']]==5,'changed attempt history')
    for j,(cmd,code,absent) in enumerate(receipt['failed']):
        require(trace['cmds'][j]==cmd and trace['failure'][str(j)]==[code,'No such file or directory']
                and absent,'lost failure receipt')
    return dict(same_thread=True,prior_seats=len(prior),attempt_turns=trace['turns'],
                unchanged_for_seconds=seconds)


def run(root,geometry,previous):
    activity=observe.result(root/'study')
    return analyse(root,geometry,previous,activity)


def analyse(root,geometry,previous,activity):
    base=root/'study'
    file=base/'private/record.sqlite'
    before=sha256(file.read_bytes()).digest()
    stamp=source(root,geometry,previous)
    other=raw.read(base)
    app=desktop.collect(root)
    require(not app['residual'],'unaccounted tool events')
    require(other['models']==app['models'],'models do not agree')
    require(sum(j['commands'] for j in other['totals'].values())==app['totals']['accounted']==app['totals']['ops'],
            'different action counts')
    data=observe.gather(base)
    pairs=compare.report(data,app)
    require(agreement(activity['activity'],activity['scores'],other,pairs),'independent audit')
    absent=unasked.measure(data)
    viewpoint=origin.measure(data)
    require(viewpoint['groups']['prospective']['n']==370,'G validation count')
    require(absent['question']['prospective']['n']==110,'L validation count')
    require(absent['after']['W_after']['n']==absent['after']['Q_after']['n']==40,'withdrawal count')
    m3,formula=track.follow(data)
    original=json.loads((previous/'study/memory.json').read_text())
    output=dict(sources=stamp,observed=activity,independent=other,desktop=app,pause=checkpoint(root),
                resumption=resumption(root),
                compare=pairs,unasked=absent,origin=viewpoint,transfer=transfer.measure(data),
                track=dict(history=m3,diagnostic=track.diagnostic(geometry,base,formula),fragments=track.fragments(data)),
                copies=copies.report(data),
                gaps=copies.restoration(data,original),selectors=masks.measure(data,original),
                union=union.report(data,original),boundary=edges.report(data),echo=echo.report(data),
                repairs=repairs.report(data,original),altered=altered.report(data,original))
    require(before==sha256(file.read_bytes()).digest(),'record changed during readback')
    host.check_source(root)
    return output


if __name__=='__main__':
    result=run(*(Path(s).resolve() for s in sys.argv[1:]))
    print(json.dumps(result,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False))
