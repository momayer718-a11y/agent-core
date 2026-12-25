"""Compare restricted desktop activity receipts to logged actions without executing logs."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import shlex
import sys

from . import host, metrics, port, world


def parse(command):
    outer=shlex.split(command)
    port.valid(len(outer)==3 and outer[:2]==['/bin/zsh','-lc'],'unknown wrapper')
    args=shlex.split(outer[2])
    port.valid(args[:3]==['python3','-B','GATE'],'unknown inner program or path')
    return args[3:]


def align(panel,target,stored,commands,extra):
    """Model the terminal guard, including invalid commands omitted from SQLite."""
    state={'felt':{},'looked':False}
    valid=[]
    refused=Counter()
    sealed_at=0
    for ordinal,command in enumerate(commands,1):
        args=parse(command)
        if sealed_at:
            refused['already closed']+=1
            continue
        try:
            state,_,sealed=port.step(panel,target,state,args)
        except ValueError as err:
            refused[str(err)]+=1
            continue
        valid.append(args)
        if sealed:
            sealed_at=ordinal
    port.valid(sealed_at and stored==valid,'different actions or missing command')
    around=Counter()
    for mention in extra:
        kind,step=mention.rsplit('@',1)
        at=int(step)
        port.valid(0<=at<=len(commands),'event ordinal')
        around[('after ' if at>=sealed_at else 'before ')+kind]+=1
    return dict(valid=len(valid),invalid=refused,extra=around)


def examine(folder,meta,commands,complete=True):
    schedule=meta['seats']
    port.valid(len({z['id'] for z in schedule.values()})==len(schedule),'reused thread')
    summary=Counter()
    extras=Counter()
    technical=Counter()
    models=Counter()
    flagged=[]
    with closing(host.connect(folder)) as db:
        seats={z[0]:z[1:] for z in db.execute(
            'SELECT token,model,isle,role,plate,panel,target FROM seats WHERE receipt is not null')}
        if complete:
            port.valid(len(seats)==304 and set(seats)==set(schedule)==set(commands),'partial metadata')
            port.valid(meta['info']['complete'] and not any(meta['info'][f] for f in
                       ['dup','unknown','miss','active','mismatch','noModel']),'incomplete roster')
        for k,entry in commands.items():
            planned,i,g,j,p,t=seats[k]
            m=schedule[k]
            port.valid((planned,'medium')==(m['model'],m['effort']),'desktop assignment')
            port.valid(entry['turns']==1 and entry['miss']==entry['nonzero']==0,'unparsed command')
            port.valid(m['counts']['started']==1 and m['counts']['completed']==1,'lifecycle')
            models[planned]+=1
            log=[json.loads(z[0]) for z in db.execute('select argv from events where token=? order by id',(k,))]
            a=align(json.loads(p),json.loads(t),log,entry['cmds'],entry['toolsSeen'])
            technical.update(a['invalid'])
            extras.update(a['extra'])
            summary['seats']+=1
            summary['gate_calls']+=len(entry['cmds'])
            summary['reconciled']+=a['valid']
            summary['refused']+=a['invalid'].total()
            summary['seats_with_refusals']+=int(bool(a['invalid']))
            if a['extra']:
                flagged.append(dict(island=i+1,role=g,extra=dict(a['extra'])))
    port.valid(summary['gate_calls']==summary['reconciled']+summary['refused'],'unexplained')
    return dict(summary=dict(summary),models=models,technical=technical,extras=extras,unusual=flagged)


def audit(root):
    results=root/'results'
    meta=json.loads((results/'desktop-metadata.json').read_text())
    commands={}
    for f in sorted(results.glob('desktop-commands-*.json')):
        rows=json.loads(f.read_text())
        port.valid(not commands.keys()&rows.keys(),'duplicate command set')
        commands.update(rows)
    folder=root/'study'
    checked=examine(folder,meta,commands)
    h,d,r=metrics.load_run(folder)
    groups={'any':{x['island'] for x in checked['unusual']},
            'nontrivial':{x['island'] for x in checked['unusual']
                          if any(not t.endswith(' true') for t in x['extra'])}}
    deletions={}
    for label,omitted in groups.items():
        rows=[(world.original(h,d,i),[r['B',i,j]['score'] for j in world.PLATES]) for i in world.ISLES
              if i+1 not in omitted]
        deletions[label]=dict(excluded=sorted(omitted),**metrics.exact_total(rows))
    checked['sensitivity']=deletions
    return checked


if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1]).resolve()),ensure_ascii=False,sort_keys=True,indent=2))
