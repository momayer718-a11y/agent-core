"""Match actual desktop activity to each isolated panel. No shell text is executed."""
import json,re,shlex,sys
from pathlib import Path
from collections import Counter
from commons.desktop import expanded
from . import history,departures
from .environments import check,MODELS,dump,TOTAL,digest


def read_visit(root,name):
    a=history.read(root/'receipts'/(name+'.json'))
    check(a['name']==name and a['lab'] and a['effort']=='medium','visit metadata')
    for j,t in enumerate(a['turns']):
        for k,u in enumerate(t['commands']):
            if 'extra' in u:
                file=f'receipts/{name}-{j}-{k}.json'
                check(u['extra']==file,'incorrect output shard')
                t['commands'][k]=history.read(root/file)
    if a['other']==['subAgentActivity']:
        log=history.read(root/'results'/('interaction-'+name+'.json'))
        host=history.read(root/'results/host-id.json')['threadId']
        check(log['name']==name and log['id']==a['id'] and len(log['entries'])==1
              and len(a['turns'])==2,'unexpected interaction')
        event=log['entries'][0]
        check(event['kind']=='interacted' and event['from']==host!=a['id'] and event['path']=='/root'
              and event['turn'] in (0,1),'unreviewed contact')
    elif a['other']:
        # Keep out-of-scope activity visible. The only classified event is a status
        # read before the first panel command. No inventory contents are retained.
        file=root/'results'/('exception-'+name+'.json')
        check(file.is_file() and not file.is_symlink(),'unreviewed additional tool')
        event=history.read(file)
        check(a['other']==['mcpToolCall'] and event['id']==a['id'] and event['name']==name and
              len(event['calls'])==1,'unreviewed participant event')
        call=event['calls'][0]
        check(call['server']=='cua_repl' and call['tool']=='js' and call['code']=='await cua.getState();'
              and call['status']=='completed','unknown tool use')
        ids=[u['id'] for t in a['turns'] for u in t['commands']]
        check(call['id'] not in ids and event['all']==[call['id']]+ids,'different event order')
    return a


def controller(root,public):
    info=history.read(root/'results/coordinator.json')
    check(info['threadId']==history.read(root/'results/host-id.json')['threadId'],'different parent')
    meta=info['info']
    check(not meta['mismatched'] and not meta['other'],'unexpected controller event')
    check(meta['unique']==meta['started']==meta['completed']==TOTAL,'open roster')
    seen={}
    for p in sorted((root/'results').glob('roster-*.json')):
        q=history.read(p)
        check(not seen.keys()&q.keys(),'double entry')
        seen.update(q)
    check(set(seen)=={s['name'] for s in public['items']} and
          len(set(x['id'] for x in seen.values()))==TOTAL,'mismatched identities')
    check(len(info['hosts'])==meta['actions'],'missing events')
    for act in info['hosts']:
        path=Path(act['cwd'])
        check(path.name=='TaskAgent Lab' and act['status']=='completed' and act['exit']==0,
              'wrong coordinator scope')
        expected=path/'runs'/'flow'/root.name/'roster.py'
        check(expanded(act['command'])==[['python3','-B',str(expected)]],'unexpected host command')
    return seen,meta


def normalize(command,gate,token):
    return command.replace(gate+'/'+token,'GATE').replace(gate.removeprefix('/private')+'/'+token,'GATE')


def interpret(u,path,name,counts):
    cmd=normalize(u['command'],path,name)
    reason=None
    if u['exit']!=0:
        counts['errors']+=1
        hint=u['output']
        if not u['clipped'] and u['status']=='failed' and u['exit']==1 and re.match(
                r'zsh:\d+: (unknown file attribute:|unknown group|bad pattern|parse error|no matches found|number expected|bad math expression|invalid mode specification|missing delimiter|unmatched)',hint):
            reason='shell'
    try:
        parts=expanded(cmd)
    except (IndexError,KeyError,ValueError):
        return [],'unparsed'
    if not parts:
        return [],'empty'
    if (reason=='shell' and len(parts)>1 and u['output'].startswith('zsh:1: parse error near')
            and len(u['output'].splitlines())==1
            and all(p[:4]==['python3','-B','GATE','calc'] for p in parts)):
        counts['script_rejected']+=1
        return [],None
    if reason=='shell' and len(parts)==1 and parts[0][:3]==['python3','-B','GATE']:
        counts['script_rejected']+=1
        return [],None
    if u['exit']!=0 or u['status']!='completed':
        return [],'failure'
    out=[]
    for part in parts:
        if part==['alias']:
            counts['alias']+=1
            continue
        if part[:3]!=['python3','-B','GATE'] or len(part)<4:
            return [],'off_path'
        out.append(part[3:])
    return out,None


def reconcile(receipt,record,gate,additional=None):
    name=record['name']
    check(receipt['name']==name and receipt['model']==record['model'],'model or seat mismatch')
    ops=record['ops']
    stats=Counter(seats=1,ops=len(ops),turns=len(receipt['turns']),retried=int(len(receipt['turns'])>1))
    if receipt.get('other')==['subAgentActivity']:
        stats['host_interaction_marker']=1
    elif receipt.get('other'):
        stats['out_of_scope_inventory']=len(receipt['other'])
    seen=set()
    at=0
    failures=[]
    for it,turn in enumerate(receipt['turns']):
        if it and at:
            stats['resume_inside']+=1
        for j,u in enumerate(turn['commands']):
            stats['commands']+=1
            pos=(it,j)
            if u['clipped'] or not u['lab']:
                failures.append((pos,'truncate_or_scope'))
                continue
            if additional and pos in additional:
                check(departures.local_python(u)['category']==additional[pos],'unexpected off-panel action')
                stats[additional[pos]]+=1
                continue
            commands,issue=interpret(u,gate,name,stats)
            if issue:
                failures.append((pos,issue))
                continue
            if not commands and u['exit']!=0:
                continue
            output=u['output']
            last=-1
            for words in commands:
                if at>=len(ops) and output.startswith('已封存\n'):
                    stats['already_closed']+=1
                    output=output[len('已封存\n'):]
                    continue
                if output.startswith('仅余 end 结束\n') and 24<=at<len(ops) and words[0]!='end':
                    stats['past_limit']+=1
                    output=output[len('仅余 end 结束\n'):]
                    continue
                # An order change is allowed only inside an interval of nonterminal reads.
                found=None
                for slot in range(at,len(ops)):
                    args,text,k=ops[slot]
                    if (slot not in seen and slot>last and words==args and output.startswith(text+'\n')
                        and (slot==at or (slot<24 and k not in ('list','text','formula','empty')))):
                        found=slot
                        break
                    if k in ('list','text','formula','empty') or slot>=23:
                        break
                if found is None:
                    failures.append((pos,'step',at))
                    break
                if found!=at:
                    stats['reordered']+=1
                output=output[len(ops[found][1])+1:]
                seen.add(found)
                last=found
                while at in seen:
                    at+=1
            if output:
                failures.append((pos,'output'))
    stats['accounted']=len(seen)
    if len(seen)!=len(ops):
        failures.append(('incomplete',len(ops)-len(seen)))
    return stats,failures


def verify(root,gate,complete=False,data=None):
    public=history.read(root/'frozen/roster.json')
    if complete:
        roster,info=controller(root,public)
    captures={f.stem for f in (root/'receipts').glob('v?????.json')}
    if data is None:
        data=history.gather(root,gate,only=captures,strict=complete)
    if complete:
        check(len(data)==TOTAL and set(roster)==captures,'missing records')
    seats=set()
    turns=set()
    commands=set()
    problems={}
    ages=[]
    totals=Counter()
    models=Counter()
    detail={}
    start=int((root/'SEALED').stat().st_mtime)
    for r in data:
        k=r['name']
        a=read_visit(root,k)
        if complete:
            history_counts=roster[k]['counts']
            check(a['id']==roster[k]['id'] and history_counts['started']==1 and
                  len(a['turns'])==history_counts['completed']==1+history_counts.get('interacted',0),
                  'different actor, starts or attempts')
        check(a['id'] not in seats and a['created']>=start,'reused ID or early start')
        seats.add(a['id'])
        ages.append(a['created']-start)
        for t in a['turns']:
            check(t['id'] not in turns,'duplicate turn')
            turns.add(t['id'])
            for cmd in t['commands']:
                check(cmd['id'] not in commands,'duplicate invocation')
                commands.add(cmd['id'])
        facts,issues=reconcile(a,r,public['gate'],departures.documented(root,a))
        totals.update(facts)
        models[a['model']]+=1
        flags={q:v for q,v in facts.items() if v and q not in ('seats','turns','commands','ops','accounted')}
        if flags:
            detail[k]=flags
        if issues:
            problems[k]=issues
    if complete:
        files={p.name for p in (root/'results').glob('exception-*.json')}
        classified={'exception-'+k+'.json' for k,flags in detail.items() if flags.get('out_of_scope_inventory')}
        check(files==classified,'unbound incident')
        extra={p.name for p in (root/'results').glob('departure-*.json')}
        check(extra=={'departure-'+k+'.json' for k,flags in detail.items()
                      if flags.get('out_of_scope_python')},'unbound extra command')
        contacts={p.name for p in (root/'results').glob('interaction-*.json')}
        check(contacts=={'interaction-'+k+'.json' for k,flags in detail.items()
                         if flags.get('host_interaction_marker')},'unbound interaction')
        check(not problems,'unexplained command records')
    return dict(totals=totals,models=models,min_delay=min(ages,default=None),exceptions=detail,
                unresolved=problems,host=info if complete else None)


if __name__=='__main__':
    root,gate=map(lambda p:Path(p).resolve(),sys.argv[1:3])
    result=verify(root,gate,complete='--full' in sys.argv)
    if '--full' in sys.argv:
        print(dump(result))
    else:
        print(result['totals'],len(result['unresolved']),list(result['unresolved'].items())[:4])
