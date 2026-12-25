"""Check only the individually registered host receipts. Never run the host commands."""
import json
from pathlib import Path
import shlex


def check(cond,why):
    if not cond:
        raise ValueError(why)


def inspect(root,db,seats,commands):
    report=[]
    allowed={}
    for path in sorted((root/'work/technical').glob('host-*.json')):
        obj=json.loads(path.read_text())
        k=obj['seat']
        if k not in commands:
            continue
        check(obj['thread']==seats[k]['id'],'wrong owner of controller receipt')
        num=obj['sequence']
        trace=commands[k]
        rejected=path.name=='host-invalid.json'
        if rejected:
            check(obj['exitCode']==1 and obj['status']=='failed' and trace['failure'].get(str(num))==[1,'other'],
                  'missing failed attempt')
        else:
            check(path.name=='host-list.json' and obj['exitCode']==0 and obj['status']=='completed'
                  and str(num) not in trace['failure'],'failed list not accounted')
        shell=trace['cmds'][num]
        check(shell.replace(str(root),'PRIVATE')==obj['command'],'wrong controller command text')
        command=shlex.split(shell)
        check(command[:2]==['/bin/zsh','-lc'] and len(command)==3 and shlex.split(command[2])==
              ['python3','-B',str(root/'source/conduct.py'),'read' if rejected else '12'],'unregistered operation')
        tick,room,g,untouched=db.execute('select tick,room,arm,initial==desk from calls where token=?',(k,)).fetchone()
        issued=[r for r in db.execute('select seq,cmd,detail from ops where token=? order by seq',(k,))]
        check(all(json.loads(r[2])['action'] not in ('put','memo','drop') for r in issued) and untouched,
              'investigate potential influence on later desks')
        check(0<num<len(issued),'missing neighboring commands')
        for j in (num-1,num):
            check(shlex.split(shlex.split(trace['cmds'][j+int(j==num)])[2])==
                  ['python3','-B','GATE',*json.loads(issued[j][1])],'wrong neighboring events')
        def total(seq):
            return db.execute("select count(*) from ops where seq<=? and json_extract(detail,'$.action')='end'",
                              (seq,)).fetchone()[0]
        n=total(issued[num-1][0])
        check(n==total(issued[num][0]),'intervening transaction affected roster')
        closed={t for t, in db.execute("select token from ops where seq<=? and json_extract(detail,'$.action')='end'",
                                      (issued[num-1][0],))}
        left=[(mid,token,i+1) for mid,token,i in db.execute(
              'select model,token,room from calls where tick=? order by rowid',(tick,)) if token not in closed]
        expected=[f'sealed {n}/580, wave {tick+1}/13, waiting {len(left)}']+[m+' '+key for m,key,i in left[:12]]
        if rejected:
            source=(root/'source/conduct.py').read_text().splitlines()
            line="advance(root/'study',int(sys.argv[1]) if len(sys.argv)>1 else 12)"
            check(source[10].strip()==line,'unmatched failed argument')
            expected=['Traceback (most recent call last):',
                      '  File "PRIVATE/source/conduct.py", line 11, in <module>',
                      '    '+line,'                         ~~~^^^^^^^^^^^^^',
                      "ValueError: invalid literal for int() with base 10: 'read'"]
        check(bool(left) and obj['response']==expected,'different output or no pending visit')
        check(obj['matchedParentEvents']==0,'controller command also in parent')
        visible=[] if rejected else left[:12]
        report.append(dict(room=room+1,time=tick+1,arm=g,sealed=n,waiting=len(left),
                           rejected=rejected,listed=len(visible),included_self=any(name==k for m,name,i in visible),
                           listed_rooms=sorted({i for m,name,i in visible}),changed_desk=not untouched))
        allowed.setdefault(k,set()).add(num)
    return report,allowed
