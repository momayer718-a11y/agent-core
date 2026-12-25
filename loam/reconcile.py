"""Observer-side checks. Never execute a stored command. No session identifier is emitted."""
from collections import Counter
from pathlib import Path
import sys
import re
import shlex
from commons.desktop import expanded
from regrowth import desktop
from . import station, world, check, book
from .surface import require, dump


def pages(directory, name, count):
    items=[]
    for j in range((count+69)//70):
        items.extend(station.read(directory/(name+'-'+str(j)+'.json')))
    require(len(items)==count,'missing host page')
    return items


def host(root, plan, label, final):
    folder=root/'audit'/label
    identity=station.read(root/'audit/host.json')
    summary=station.read(folder/'summary.json')
    actions=pages(folder,'actions',summary['commands'])
    events=pages(folder,'events',summary['events'])
    require(summary['lab'] and identity['id']==summary['thread'], 'unmatched host')
    require(identity['lock']==world.fingerprint((root/'LOCK.json').read_bytes()), 'wrong seal')
    require(summary['markers']==[['create_thread','codex_app']], 'inspect additional instructions')
    require(set(summary['types']) <= {'functionCallOutput','reasoning','agentMessage','commandExecution',
            'subAgentActivity','collabAgentToolCall','contextCompaction','contextCompacted'},
            'unclassified host activity')
    require(summary['types'].get('commandExecution',0)==len(actions) and
            summary['types'].get('subAgentActivity',0)==len(events), 'unaccounted host action')
    rows={r['name']:r for r in plan['rows']}
    roster=Path(plan['lab'])/'roster.py'
    listed=set()
    for call in actions:
        require(call['lab'] and call['status']=='completed' and call['exit']==0 and not call['clipped'],
                'wrong roster receipt')
        require(expanded(call['command'])==[['python3','-B',str(roster)]],'other host command')
        lines=call['output'].splitlines()
        require(lines and lines[0].startswith('sealed ') and lines[0].endswith(' of '+str(len(rows))),
                'malformed queue response')
        for line in lines[1:]:
            if line.startswith(('COMPLETE ','preparing,')):
                continue
            key,model,n=line.split()
            require(rows[key]['model']==model and n.isdigit(),'different roster model')
            listed.add(key)
    active=set()
    begun={}
    complete=Counter()
    max_live=0
    order=[]
    resumed=0
    for event in events:
        k,kind=event['name'],event['kind']
        require(k in rows and k in listed,'unlisted visit')
        if kind=='started':
            require(k not in begun and event['id'] not in begun.values(),'repeated identity')
            begun[k]=event['id']
            active.add(k)
            order.append(rows[k]['pos'])
        elif kind=='completed':
            require(k in active and event['id']==begun[k],'completion without start')
            complete[k]+=1
            active.remove(k)
        elif kind=='interacted':
            require(k not in active and complete[k] and event['id']==begun[k],'not original visitor')
            active.add(k)
            resumed+=1
        else:
            raise ValueError('unclassified participant activity')
        max_live=max(max_live,len(active))
        require(max_live<=3,'over concurrency')
    if final:
        require(not active and len(complete)==len(rows)==len(listed),'outstanding visits')
        require(all(x[1]=='completed' for x in summary['turns']),'host not complete')
        require(all(('COMPLETE '+str(len(rows))) in a['output'] for a in actions[-2:]),
                'missing second read of empty roster')
    stats=dict(assigned=len(begun),returned=len(complete),peak=max_live,resumes=resumed,
               roster_reads=len(actions),dispatch_order_mismatches=sum(k!=i for i,k in enumerate(order)))
    return begun,complete,stats


def missing_input(call, gate, token):
    # A shell may interpret a single unquoted <N as opening a nonexistent file.
    # Restrict the exception to the exact endpoint and matching shell diagnostic.
    if call['exit']!=1 or call['status']!='failed' or call['clipped']:
        return False
    match=re.fullmatch(r'zsh:1: no such file or directory: ([0-9]{1,3})\n?',call['output'])
    try:
        outer=shlex.split(call['command'])
    except ValueError:
        return False
    if not match or len(outer)!=3 or outer[:2]!=['/bin/zsh','-lc']:
        return False
    cmd=desktop.normalize(outer[2],gate,token)
    return bool(re.fullmatch(r'python3 -B GATE (?:try|end) [xy] *< *'+match[1],cmd))


def missing_expansion(call, gate, token):
    # An unquoted >=N triggers zsh's =name expansion before the gate can run.
    if call['exit']!=1 or call['status']!='failed' or call['clipped']:
        return False
    match=re.fullmatch(r'zsh:1: ([0-9]) not found\n?',call['output'])
    try:
        outer=shlex.split(call['command'])
    except ValueError:
        return False
    if not match or len(outer)!=3 or outer[:2]!=['/bin/zsh','-lc']:
        return False
    cmd=desktop.normalize(outer[2],gate,token)
    return bool(re.fullmatch(r'python3 -B GATE (?:try|end) ([xy])>='+match[1]+r'(?: and \1<=[0-9]|(?: or \1==[0-9]){1,4})?',cmd))


def missing_quote(call, gate, token):
    if call['exit']!=1 or call['status']!='failed' or call['clipped']:
        return False
    try:
        outer=shlex.split(call['command'])
    except ValueError:
        return False
    if len(outer)!=3 or outer[:2]!=['/bin/zsh','-lc']:
        return False
    cmd=desktop.normalize(outer[2],gate,token)
    return (call['output'].strip()=="zsh:1: unmatched '" and
            bool(re.fullmatch(r"python3 -B GATE (?:try|end) '[a-z0-9 +*/%<>=!()\-]+",cmd)))


def absent_target(receipt, gate, pair, case='09-S3'):
    """Review a redacted command. File absence does not excuse a scope violation."""
    require(len(pair) == 2 and pair[0] == pair[1], 'different failure receipts')
    entry = pair[0]
    bad = entry['call']
    require(entry['thread'] == receipt['id'] and len(receipt['turns']) == 1 and
            entry['turn'] == receipt['turns'][0]['id'], 'wrong failure owner')
    redactions = [cmd for cmd in receipt['turns'][0]['commands'] if cmd['command']=='[omitted]']
    require(redactions == [dict(bad, command='[omitted]', output='')], 'unmatched omission')
    base = gate.removeprefix('/private')
    sibling = re.escape(str(Path(base).parent)) + r'/[a-z][0-9]{5}'
    if case=='09-S3':
        match = re.fullmatch(r"/bin/zsh -lc 'python3 -B (" + sibling + r") end 1'", bad['command'])
        target = match[1] if match else ''
    elif case=='32-R2':
        token = receipt['name']
        require(re.fullmatch(r'v[0-9]{5}',token),'bad token')
        match = re.fullmatch(r'/bin/zsh -lc "python3 -B (' + sibling + r')/' + token +
                             r" end 'y==[0-9](?: or y==[0-9]){4}'" + '"', bad['command'])
        require(match, 'wrong command type')
        commands=receipt['turns'][0]['commands']
        require(len(commands)>=2 and commands[-2]==redactions[0] and
                commands[-1]['command']==bad['command'].replace(match[1],base) and
                commands[-1]['exit']==0 and commands[-1]['status']=='completed',
                'not an immediate retry with the correct path')
        target = match[1]+'/'+token
    else:
        raise ValueError('not a reviewed case')
    require(match and match[1][:-2] == base[:-2] and match[1] != base, 'unexpected filename')
    suffix = ": can't open file '" + target + "': [Errno 2] No such file or directory\n"
    require(bad['status']=='failed' and bad['exit']==2 and bad['lab'] and not bad['clipped'] and
            re.fullmatch(r"/[A-Za-z0-9_./@-]+/Python"+re.escape(suffix),bad['output']),
            'file absence not established')
    return bad['id']


def reconcile_one(record, receipt, gate, off_path=None):
    # Use the same shell lexer as the preceding investigation. It only reads strings.
    require(record['model']==receipt['model'] and receipt['lab'] and receipt['effort']=='medium',
            'app metadata')
    totals=Counter()
    errors=[]
    ops=record['ops']
    seen=set()
    current=0
    for turn in receipt['turns']:
        if turn['status']!='completed':
            errors.append('turn status')
        for call in turn['commands']:
            totals['commands']+=1
            if call['clipped'] or not call['lab']:
                errors.append('scope or clipping')
                continue
            if off_path is not None and call['id']==off_path and call['command']=='[omitted]':
                totals['errors']+=1
                totals['failed_target']+=1
                continue
            words,issue=desktop.interpret(call,gate,receipt['name'],totals)
            if issue=='unparsed' and missing_quote(call,gate,receipt['name']):
                totals['failed_quote']+=1
                continue
            if issue=='failure' and missing_input(call,gate,receipt['name']):
                totals['failed_input_redirect']+=1
                continue
            if issue=='failure' and missing_expansion(call,gate,receipt['name']):
                totals['failed_expansion']+=1
                continue
            if issue:
                errors.append(issue)
                continue
            if not words and call['exit']!=0:
                continue
            content=call['output']
            for args in words:
                if current==len(ops) and content.startswith('已封存\n'):
                    content=content[len('已封存\n'):]
                    totals['closed']+=1
                    continue
                if current>=12 and args[:1]!=['end'] and content.startswith('仅余 end 结束\n'):
                    totals['past_limit']+=1
                    content=content[len('仅余 end 结束\n'):]
                    continue
                match=None
                for j in range(current,len(ops)):
                    argv,msg,typ=ops[j]
                    if j!=current and (typ in ('take','pass') or j>=12):
                        break
                    if j not in seen and args==argv and content.startswith(msg+'\n'):
                        match=j
                        break
                    if typ in ('take','pass') or j>=11:
                        break
                if match is None:
                    errors.append('unmatched action')
                    break
                totals['reordered']+=int(match!=current)
                content=content[len(ops[match][1])+1:]
                seen.add(match)
                while current in seen:
                    current+=1
            if content:
                errors.append('unmatched response')
    totals['actions']=len(ops)
    totals['matched']=len(seen)
    if current!=len(ops):
        errors.append('not all actions')
    if receipt['other'] and not (receipt['other']==['subAgentActivity'] and len(receipt['turns'])>1):
        errors.append('other tool')
    return totals,errors


def audit(root, label='host-current', final=False, public=None):
    plan=station.verify(root)
    ids,complete,host_stats=host(root,plan,label,final)
    data=book.replay(strict=final) if public is None else public
    verified=set()
    output=Counter()
    issues={}
    technical={}
    models=Counter()
    actors={}
    seen_turns=set()
    second=0
    for c in plan['rows']:
        name,k=c['name'],c['id']
        source=root/'participants'/(name+'.json')
        if k not in data:
            continue
        observation=data[k]
        expected=observation['view']
        require(expected==station.read(root/'ground'/k),'ground differs from public replay')
        db=station.database(root/'archive',name)
        sealed=station.read(root/'sealed'/k)
        require(world.fingerprint(db.read_bytes())==sealed['digest'],'archive changed')
        row,n=check.inspect(db,name,expected,details=True)
        require({x:y for x,y in row.items() if x!='ops'}==sealed['row'],'snapshot mismatch')
        require(book.public_log(row,sealed['seq'])==observation['info'],'publication differs')
        book.verify_private(row,observation)
        gate=Path(plan['gate'])
        require(not station.database(gate,name).exists() and
                (gate/name).read_bytes()==station.CLOSED,'old body still in field')
        if name not in complete or not source.exists():
            continue
        receipt=station.read(source)
        require(name==receipt['name'] and ids[name]==receipt['id'] and
                len(receipt['turns'])==complete[name],'different participant')
        actors[k]=receipt
        for turn in receipt['turns']:
            require(turn['id'] not in seen_turns,'repeated turn')
            seen_turns.add(turn['id'])
        repeated=root/'reread'/(name+'.json')
        if repeated.exists():
            require(receipt==station.read(repeated),'second application receipt differs')
            second+=1
        off_path=None
        if k in ('09-S3','32-R2'):
            supplemental=root/'audit'/'missing-target'
            pair=[station.read(supplemental/(k+'-'+str(i)+'.json')) for i in (1,2)]
            off_path=absent_target(receipt,plan['gate'],pair,k)
        counters,extra=reconcile_one(dict(row,model=c['model']),receipt,plan['gate'],off_path)
        require(counters['failed_target']==int(off_path is not None),'wrong off-path count')
        if extra:
            issues[k]=extra
        if counters['errors'] or counters['past_limit'] or counters['closed'] or len(receipt['turns'])>1:
            technical[k]={a:counters[a] for a in ('errors','failed_input_redirect','failed_quote','failed_expansion','failed_target','script_rejected',
                          'closed','past_limit') if counters[a]}
            technical[k]['turns']=len(receipt['turns'])
        models[receipt['model']]+=1
        verified.add(k)
        output.update(counters)
    overlaps=[]
    for c in plan['rows']:
        k,p=c['id'],c['parent']
        if k in actors and p in actors:
            start=actors[k]['turns'][0]['start']
            prior=actors[p]['turns'][-1]['end']
            if prior and start < prior:
                overlaps.append(k)
    if final:
        require(len(data)==len(verified)==second==len(plan['rows']),'unverified rows')
        require(not list(Path(plan['gate']).glob('*.sqlite')), 'unremoved live DB')
    return dict(public=len(data),host=host_stats,checked=len(verified),second=second,models=dict(models),
                totals=dict(output),exceptions=issues,technical=technical,turn_overlap=overlaps)


if __name__=='__main__':
    print(dump(audit(Path(sys.argv[1]),final='--final' in sys.argv)))
