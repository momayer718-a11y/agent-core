"""Extra check for explicitly authorized technical restarts of the same host.

The single-turn auditor is unchanged. Validate the original, unmodified records,
including every technical message, prefix of completed visits and remaining roster.
Never output the local addresses or private application ids.
"""
from pathlib import Path
import sys

from commons.desktop import expanded
from loam import station as base
from . import audit, pages, station, world as w, verify
from .surface import require,dump


def markers(turns):
    return [['codex_app','create_thread']]+[['codex_app','send_message_to_thread']]*(turns-1)


def resume(n,size):
    return f'用户已授权本轮四班中断后按原计划恢复。你刚才在名册尚未 COMPLETE 时提前结束，本次请从你自己原会话继续，当前已封存 {n}/{size}。已派 {n} 位，已封存者不得重新派发。先按原命令重新查看名册，再按原来规则分发全部剩余 {size-n} 位，最多同时三位。不要停在某一批或一段时间的进度，不要因为运行时间长自行结束，名册显示 COMPLETE 并且所有发出的编号都已返回才是完成条件。继续严格沿用原权限、指定型号、medium、fork_turns="none" 和消息模板，不给来访者任何额外信息。主持人只执行原名册命令，继续用内置智能体管理工具。不要重采、代做、换人。压缩后用 list_agents 核实已分发编号，等有人返回就补位。没有阻断就直接继续到全部完成再汇总。'


def evidence(root,plan,h,reports,final=True):
    folder=root/'audit'
    turns=h['turns']
    need=markers(len(turns))
    require(len(reports)==len(turns) and h['markers']==need and
            h['kinds'].count('functionCallOutput')==len(turns),'unexpected host messages')
    size=w.SIZE[plan['gen']]
    cuts=[]
    offset=0
    for i,(turn,report) in enumerate(zip(turns,reports,strict=True)):
        require(turn['id']==report['id'] and report['marker']==need[i][1] and
                report['source']==reports[0]['source'] and report['status']==turn['status'] and
                len(turn['commands'])==report['lists'],'turn audit')
        if i==0:
            require(report['message']==base.read(folder/'initial.json')['message'],'original order')
        else:
            prev=base.read(folder/f'break{i}.json')
            memo=base.read(folder/f'break{i}note.json')
            require(prev['id']==h['id'] and prev['markers']==need[:i] and prev['turns']==turns[:i] and
                    prev['activity']==h['activity'][:offset] and prev['kinds']==h['kinds'][:len(prev['kinds'])] and
                    prev['tools']==h['tools'][:len(prev['tools'])],'different prefix')
            require(all(q['status']=='completed' for q in prev['turns']),'unresolved break')
            begun={r['name'] for r in prev['activity'] if r['kind']=='started'}
            done={r['name'] for r in prev['activity'] if r['kind']=='completed'}
            n=memo['completed']
            require(begun==done==set(plan['names'][:n]) and n==memo['started']==memo['returned']
                    and (not cuts or n>cuts[-1]) and n<size and memo['stage']==plan['gen'],'gap')
            require(resume(n,size)==report['message']==memo['message'],'different recovery instructions')
            output=turn['commands'][0]['output'].splitlines()
            require(output[0]==f'sealed {n}' and output[1].split()[0]==plan['names'][n],
                    'did not continue directly with next')
            cuts.append(n)
        offset+=report['activities']+report['lists']
    require(offset==len(h['activity']),'activity count')
    if final:
        require(all(t['status']=='completed' for t in turns),'host not complete')
        require({p.name for p in folder.glob('break*.json')}==
                {f'break{i}{label}.json' for i in range(1,len(turns)) for label in ('','note')},'extra break')
    return cuts


def host(receipt, roster, plan):
    require(receipt['lab'] and receipt['markers'] == markers(len(receipt['turns']))
            and all(t['status'] == 'completed' for t in receipt['turns']), 'host origin')
    require(set(receipt['kinds']) <= {'functionCallOutput','reasoning','agentMessage','commandExecution',
            'subAgentActivity','collabAgentToolCall','contextCompaction','contextCompacted'}
            and set(receipt['tools']) <= {'wait','listAgents','list_agents'}, 'unclassified host actions')
    commands = {cmd['id']:cmd for t in receipt['turns'] for cmd in t['commands']}
    require(receipt['kinds'].count('commandExecution') == len(commands) and
            len(receipt['activity']) == len(commands)+receipt['kinds'].count('subAgentActivity'),
            'missing host events')
    want = [name for case,name in roster]
    cases = {name:case for case,name in roster}
    listed, active, done, identified = set(),set(),set(),{}
    peak = resumes = 0
    final = False
    for event in receipt['activity']:
        if event['kind'] == 'list':
            cmd = commands.pop(event['id'])
            require(cmd['lab'] and cmd['status']=='completed' and cmd['exit']==0 and not cmd['clipped']
                    and expanded(cmd['command']) == [['python3','-B',str(Path(plan['lab'])/'roster.py')]],
                    'wrong host command')
            header, *lines = cmd['output'].splitlines()
            require(header.startswith('sealed ') and header[7:].isdigit(), 'invalid roster')
            for line in lines:
                if line == 'COMPLETE':
                    require(int(header[7:]) == len(roster), 'premature end')
                    final = True
                elif line != 'preparing, recheck same roster':
                    name, model, ops = line.split()
                    require(name in cases and model==cases[name]['model'] and ops.isdigit(), 'unknown seat')
                    listed.add(name)
            continue
        key = event['name']
        require(key in listed, 'seat not previously issued')
        if event['kind'] == 'started':
            require(key not in identified and event['id'] not in identified.values(), 'duplicate identity')
            identified[key] = event['id']
            active.add(key)
        elif event['kind'] == 'completed':
            require(key in active and identified[key] == event['id'], 'completion mismatch')
            active.remove(key)
            done.add(key)
        elif event['kind'] == 'interacted':
            require(key in done and key not in active and identified[key]==event['id'], 'invalid repeat')
            active.add(key)
            resumes += 1
        else:
            raise ValueError('unknown activity')
        peak = max(peak,len(active))
    require(final and not active and not commands and done == set(want) == set(identified), 'unfinished host')
    require(peak <= 3 and len(identified)==len(roster), 'concurrency or count')
    return identified, dict(started=len(identified), returned=len(done), peak=peak,
                            order_mismatches=sum(x!=y for x,y in zip(want, identified, strict=True)),
                            resumes=resumes, lists=receipt['kinds'].count('commandExecution'))


def one(root):
    plan=station.verify(root)
    g=plan['gen']
    data,roster,status=station.snapshot(root,plan)
    require(status['complete'] and data==pages.replay(g),'missing or altered visits')
    verify.audit(g,data)
    folder=root/'audit'
    raw=base.read(folder/'one.json')
    receipts=base.read(folder/'deliveryone.json')
    require(raw==base.read(folder/'two.json') and receipts==base.read(folder/'deliverytwo.json'),
            'different two reads')
    cuts=evidence(root,plan,raw,receipts)
    confirmed,stats=host(raw,roster,plan)
    for label in ('one','two'):
        files=root/'visits'/label
        require({q.stem for q in files.glob('*.json')}==set(confirmed),'visitor range')
        for name,ident in confirmed.items():
            require(base.read(files/(name+'.json'))['id']==ident,'wrong actual visitor')
    # Run the frozen visitor-side checker including both receipts. Completeness
    # and identity have been verified against the whole multi-turn host above.
    result=audit.one(root,second='two',complete=False)
    require(result['activity']['visits']==w.SIZE[g] and result['double_read'],'not everyone')
    result.update(host=stats,complete=True)
    if not cuts:
        require(result==audit.one(root,second='two',complete=True),'single-turn comparison')
    return dict(**result,host_breaks=cuts,verified_host_messages=len(receipts))


if __name__=='__main__':
    print(dump(one(Path(sys.argv[1]))))
