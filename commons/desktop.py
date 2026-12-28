"""Offline cross-check of local desktop receipts. No shell or child commands are executed."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import re
import shlex
import sqlite3
import sys
from . import incidents


def check(ok,label):
    if not ok:
        raise ValueError(label)


def lex(shell):
    outer=shlex.split(shell)
    check(len(outer)==3 and outer[:2]==['/bin/zsh','-lc'],'unsupported launcher')
    stream=shlex.shlex(outer[2],posix=True,punctuation_chars=';&|\n')
    stream.whitespace=stream.whitespace.replace('\n','')
    stream.commenters=''
    stream.whitespace_split=True
    out=[]
    words=[]
    for s in stream:
        if s and s.strip('\n') in ('',';','&&'):
            if words:
                out.append(words)
            words=[]
        else:
            words.append(s)
    if words:
        out.append(words)
    return out


def values(names):
    if len(names)==1 and (m:=re.fullmatch(r'\{([0-9]+)\.\.([0-9]+)\}',names[0])):
        a,b=map(int,m.groups())
        check(1<=a<=b<=24,'unsupported range')
        return list(map(str,range(a,b+1)))
    check(0<len(names)<=24 and all(re.fullmatch(r'[a-zA-Z_0-9]+',n) for n in names),'unsupported loop list')
    return names


def expanded(shell):
    # Only the simple word loops / path aliases actually supported here are recognized.
    # Leave any other shell constructs for separate review.
    groups=lex(shell)
    groups2=[]
    bindings={}
    variable=re.compile(r'\$\{([a-zA-Z_]\w*)\}|\$([a-zA-Z_]\w*)')
    def sub(words):
        return [variable.sub(lambda m:bindings[m[1] or m[2]],w) for w in words]
    while groups:
        head=groups.pop(0)
        if head[0]=='for':
            check(len(head)>3 and head[2]=='in' and groups and groups[0][0]=='do','unsupported for')
            var=head[1]
            check(re.fullmatch(r'[A-Za-z_]\w*',var),'unsupported iterator')
            body=[groups.pop(0)[1:]]
            while groups and groups[0]!=['done']:
                body.append(groups.pop(0))
            check(groups and groups.pop(0)==['done'],'unterminated for')
            for val in values(head[3:]):
                bindings[var]=val
                groups2.extend(sub(line) for line in body if line)
            del bindings[var]
        elif len(head)==1 and re.fullmatch(r'[a-zA-Z_]\w*=GATE',head[0]):
            bindings[head[0].split('=')[0]]='GATE'
            groups2.append(['alias'])
        else:
            groups2.append(sub(head))
    return groups2


def reconcile(token,trace,ops,known,registered_host_events=()):
    def read_like(arguments):
        # Treat a single malformed read token as a failed read. Such a token
        # cannot be the verb of a write command in the panel.
        return bool(arguments) and (arguments[0] in {'see','read','sense','calc'} or
                   (len(arguments)==1 and re.fullmatch(r'(see|read|sense|calc) .+',arguments[0])))
    stats=Counter(seats=1,commands=len(trace['cmds']),ops=len(ops),turns=trace['turns'],
                  errors=trace['nonzero'],other_tools=len(trace['toolsSeen']),truncated=trace['miss'])
    issues=[]
    cursor=0
    matched=set()
    final_read={}
    failed={int(i):info for i,info in trace['failure'].items()}
    check(len(failed)==trace['nonzero'],'failure receipt mismatch')
    check(trace['turns']==len(trace['breaks']) and trace['breaks'][0]==0,'turn count')
    for j,shell in enumerate(trace['cmds']):
        why=failed.get(j)
        if j in registered_host_events:
            stats['host_rejected' if why else 'host_list']+=1
            continue
        if j and j in trace['breaks'] and 0<cursor<len(ops):
            stats['continued_after_entry']+=1
        try:
            if why and tuple(why)==(1,'unmatched'):
                outer=shlex.split(shell)
                if (outer[:2]==['/bin/zsh','-lc'] and len(outer)==3
                        and re.fullmatch(r"python3 -B 'GATE' (calc|put|end) [^;|&]*'[^';|&]+",outer[2])
                        and outer[2].count("'")==3):
                    stats['shell_rejected']+=1
                    continue
            if why and tuple(why)==(127,'no such file or directory'):
                steps=lex(shell)
                if (steps[:2]==[['G=GATE'],["P=python3 -B '$G'"]] and len(steps)>2
                        and all(a[:2]==['$P','calc'] and len(a)==3 for a in steps[2:])):
                    stats['failed_alias']+=1
                    continue
            segments=expanded(shell)
        except (ValueError,KeyError,IndexError):
            issues.append([j,'shell'])
            continue
        for pos,argv in enumerate(segments):
            if argv==['true']:
                stats['true_after' if cursor==len(ops) else 'true_before']+=1
                continue
            if argv==['alias']:
                stats['gate_alias']+=1
                continue
            if argv[:1]==['echo'] and len(argv)==2 and re.fullmatch(r'(?:row)?[1-9][0-9]?',argv[1]):
                stats['echo_labels']+=1
                continue
            if len(argv)<4 or argv[:2]!=['python3','-B']:
                issues.append([j,'other'])
                continue
            if argv[2] not in ('GATE','GATEDIR/'+token):
                if (why and why[1]=='No such file or directory' and argv[2].endswith('/study/gate/'+token)
                        and trace.get('noFiles',{}).get(str(j))==len(segments)
                        and all(a[2]==argv[2] for a in segments)):
                    stats['wrong_directory']+=1
                    continue
                if why and why[1]=='Not a directory' and argv[2]=='GATE/study/gate/'+token:
                    stats['wrong_directory']+=1
                    continue
                if (why and why[1]=='No such file or directory' and argv[2].endswith('/study/gate/'+token)
                        and shell.count(' && ')==len(segments)-1 and all(
                         step[:3]==['python3','-B','GATE'] for step in segments[pos+1:])):
                    stats['wrong_directory']+=1
                    stats['after_failed_and']+=len(segments)-pos-1
                    break
                if (why and why[1]=='No such file or directory' and argv[2].startswith('GATEDIR/')
                        and argv[2][8:] not in known):
                    stats['missing_file']+=1
                    continue
                issues.append([j,'wrong path'])
                continue
            args=argv[3:]
            if (why and tuple(why)==(1,'not found') and len(segments)==1
                    and args[:1]==['calc'] and '<=' in shell and '\\(' in shell):
                stats['shell_rejected']+=1
                continue
            if (trace.get('limited',{}).get(str(j))==1 and len(segments)==1
                    and len(ops)>24 and args[0]!='end'):
                stats['over_limit']+=1
                stats['limited_in_parallel']+=int(cursor<24)
                continue
            if why and why[0]==1 and why[1] in {
                    'bad pattern','unknown group','no matches found','parse error',
                    'bad math expression','bad substitution','number expected','missing delimiter','invalid mode specification'
                    } and pos==len(segments)-1 and (cursor==len(ops) or args!=ops[cursor] or len(segments)==1):
                stats['shell_rejected']+=1
                continue
            if cursor>=len(ops):
                stats['after_seal']+=1
                continue
            if cursor>=24 and args[0]!='end':
                stats['over_limit']+=1
                continue
            # Desktop items from concurrent reads may appear in a different order
            # from the SQLite transactions. Do not move a read across any write,
            # a seal, the command limit, or an earlier command in the same shell.
            at=None
            if args==ops[cursor] and cursor>final_read.get(j,-1):
                at=cursor
            elif read_like(args):
                for u in range(cursor,min(24,len(ops))):
                    if not read_like(ops[u]):
                        break
                    if u not in matched and u>final_read.get(j,-1) and ops[u]==args:
                        stats['reordered_read']+=1
                        at=u
                        break
            if at is not None:
                final_read[j]=at
                matched.add(at)
                while cursor in matched:
                    cursor+=1
                continue
            issues.append([j,'sequence'])
    stats['accounted']=cursor
    if cursor!=len(ops):
        issues.append([cursor,'leftover'])
    if trace['toolsSeen'] or trace['miss']:
        issues.append([-1,'tools or clipping'])
    if failed and sum(stats[x] for x in ('shell_rejected','missing_file','failed_alias','wrong_directory',
                                         'host_rejected'))<len(failed):
        issues.append([-1,'unclassified failed command'])
    if trace['turns']>1:
        stats['retried_seat']+=1
    return stats,issues


def analyse(root,meta,commands,complete=True):
    seats=meta['seats']
    info=meta['info']
    check(not any(info[k] for k in ('dup','unknown','mismatch','noModel')),'seat supply')
    check(info['complete'] and len({v['id'] for v in seats.values()})==len(seats),'roster scan')
    base=(root/'study/private/record.sqlite').resolve().as_uri()+'?mode=ro'
    totals=Counter()
    exceptions=[]
    residual=[]
    models=Counter()
    kinds=Counter()
    marker_counts=Counter()
    with closing(sqlite3.connect(base,uri=True,timeout=30)) as db:
        db.execute('BEGIN')
        permitted={k:(i,t,g,m,a) for k,i,t,g,m,a in db.execute(
            'select token,room,tick,arm,model,answer from calls')}
        if complete:
            check(len(permitted)==len(seats)==len(commands)==580,'completeness')
            check(set(permitted)==set(seats)==set(commands),'different seats')
            check(info['miss']==info['active']==0,'absent or incomplete thread')
        deviations,registered=incidents.inspect(root,db,seats,commands)
        for k,trace in commands.items():
            i,t,g,m,a=permitted[k]
            seat=seats[k]
            check(a and seat['model']==m and seat['effort']=='medium' and seat['lab'],'model, effort or host')
            if complete:
                check(seat['counts'].get('completed',0)>=1,'missing completion marker')
                check(seat['counts'].get('started',0)==1,'expected one start per seat')
                check(seat['counts']['completed']==trace['turns'],'completion count')
            marker_counts[str(sorted(seat['counts'].items()))]+=1
            models[m]+=1
            ops=[json.loads(line) for line, in db.execute('select cmd from ops where token=? order by seq',(k,))]
            stats,issues=reconcile(k,trace,ops,permitted,registered.get(k,()))
            totals.update(stats)
            flags={s:val for s,val in stats.items() if val and s not in (
                'commands','seats','ops','turns','accounted','gate_alias')}
            if issues:
                residual.append(dict(seat=k,desk=i+1,time=t+1,arm=g,issues=issues))
            if flags:
                exceptions.append(dict(desk=i+1,time=t+1,arm=g,facts=flags))
                kinds.update(flags.keys())
    return dict(totals=totals,by_visit=kinds,exceptions=exceptions,residual=residual,deviations=deviations,
                models=models,markers=marker_counts)


def collect(root,folder=None,complete=True):
    where=folder or root/'results'
    meta=json.loads((where/'desktop-metadata.json').read_text())
    commands={}
    for path in where.glob('desktop-commands-*.json'):
        part=json.loads(path.read_text())
        check(not commands.keys()&part.keys(),'duplicate desktop records')
        commands.update(part)
    return analyse(root,meta,commands,complete)


if __name__=='__main__':
    data=collect(Path(sys.argv[1]).resolve())
    print(json.dumps(data,sort_keys=True,indent=2))
    check(not data['residual'],'unexplained desktop operations')
