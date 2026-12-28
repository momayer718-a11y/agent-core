"""Check private, local Lab activity against withdrawn gates. Print totals only."""
from collections import Counter
from copy import deepcopy
import shlex
from regrowth.desktop import normalize
from pathlib import Path
import sys

from commons.desktop import expanded
from loam import station as base
from loam.reconcile import reconcile_one
from loam.surface import require, dump
from . import station, pages, verify


def host(receipt, roster, plan):
    require(receipt['lab'] and receipt['markers'] == [['codex_app','create_thread']]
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
    return identified, dict(started=len(identified), returned=len(done), peak=peak,
                            order_mismatches=sum(x!=y for x,y in zip(want, identified, strict=True)),
                            resumes=resumes, lists=receipt['kinds'].count('commandExecution'))


def input_failure(value, gate, case):
    """Only the witnessed 01-2-3L error followed by the exact quoted retry."""
    if case != '01-2-3L':
        return value, 0
    cp = deepcopy(value)
    expr = 'y<2 or y==3 or y==6 or y==7'
    for turn in cp['turns']:
        calls = turn['commands']
        for j,(call,nxt) in enumerate(zip(calls,calls[1:])):
            if not (call['exit']==1 and call['status']=='failed' and call['lab'] and not call['clipped']
                    and call['output']=='zsh:1: no such file or directory: 2\n'
                    and nxt['lab'] and nxt['exit']==0 and nxt['status']=='completed' and not nxt['clipped']):
                continue
            try:
                failed, ok = (shlex.split(normalize(i['command'], gate, value['name']))
                              for i in (call,nxt))
            except ValueError:
                continue
            if (failed==['/bin/zsh','-lc','python3 -B GATE try '+expr] and
                ok==['/bin/zsh','-lc',"python3 -B GATE try '"+expr+"'"]):
                calls.pop(j)
                return cp, 1
    return value, 0


def flagged_tool_metadata(receipt, incident):
    """Verify the recorded boundary violation. It remains an exclusion."""
    require(receipt['id'] == incident['id'] and len(receipt['turns']) == 1
            and receipt['turns'][0]['id'] == incident['turn'] and
            receipt['other'] == ['mcpToolCall']*3, 'unexpected app receipt')
    tools = incident['tools']
    require(len({t['id'] for t in tools}) == len(tools) == 6 and
            all(t['type'] == 'mcpToolCall' and t['server'] == 'cua_repl' and t['tool'] == 'js'
                for t in tools[:3]), 'unexpected tool count')
    expected = [('completed', 'await cua.getState();'),
                ('failed', 'let app = await cua.getApp("终端");'),
                ('failed', 'let app = await cua.getApp("com.apple.Terminal");')]
    require([(t['status'],t['code']) for t in tools[:3]] == expected and
            tools[3:] == [dict(type='command',id=c['id']) for c in receipt['turns'][0]['commands']],
            'unexpected tool sequence')
    return dict(case='02-4-3V', seq=29, last_generation=True, excluded_from_clean_pair=True,
                extra_tool_calls=3, status_reads=1, failed_app_lookups=2)


def one(root, primary='one', second=None, complete=False):
    plan = station.verify(root)
    h, roster, status = station.snapshot(root, plan)
    published = pages.replay(strict=complete)
    require(all(k in h and h[k]==r for k,r in published.items()), 'unmatched pages')
    verify.audit(published, strict=complete)
    confirmed, stats = {}, {}
    if complete:
        require(status['complete'] and published==h, 'pending publication')
        r = base.read(root/'audit'/(primary+'.json'))
        if second:
            require(r == base.read(root/'audit'/(second+'.json')), 'different host read')
        confirmed, stats = host(r, roster, plan)
        for label in (primary, second):
            if label:
                require({p.stem for p in (root/'visits'/label).glob('*.json')}==set(confirmed),
                        'extra or missing identities')
    totals, models = Counter(), Counter()
    ids = set()
    errors, exceptions = [], []
    for c,name in roster:
        k = c['id']
        file = root/'visits'/primary/(name+'.json')
        if k not in h or not file.exists():
            require(not complete, 'missing receipt')
            continue
        value = base.read(file)
        if second:
            require(value==base.read(root/'visits'/second/file.name), 'different visitor read '+k)
        require(value['name']==name and value['id'] not in ids and value['turns']
                and (not complete or confirmed[name]==value['id']), 'identity mismatch')
        ids.add(value['id'])
        result, row = station.checked(root, c, name, base.read(root/'sealed'/k), details=True)
        require(result == h[k], 'replay mismatch')
        inspected, failed = input_failure(value, plan['gate'], k)
        counts, issues = reconcile_one(dict(row,model=c['model']), inspected, plan['gate'])
        if failed:
            counts.update(commands=failed, errors=failed, failed_input_redirect=failed)
        if k == '02-4-3V':
            require(issues == ['other tool'] and result['info']['seq']==29
                    and c['gen']==4 and c['tags']==['3V'], 'unexpected deviation')
            metadata = base.read(root/'audit'/('incident-'+primary+'.json'))
            if second:
                require(metadata == base.read(root/'audit'/('incident-'+second+'.json')),
                        'different tool metadata')
            exceptions.append(flagged_tool_metadata(value, metadata))
        elif issues:
            errors.append((k,issues))
        totals.update(counts)
        totals.update(visits=1, turns=len(value['turns']), numeric=len(row['attempts']),
                      trials=len(result['tests']), passes=int(result['info']['end'] is None))
        models[c['model']] += 1
    if errors:
        raise ValueError('unreconciled '+str(errors))
    require(totals['matched'] == totals['actions'], 'operation gap')
    return dict(complete=complete, double_read=bool(second), host=stats,
                model_counts=dict(models), activity=dict(totals), scope_exceptions=exceptions,
                visits_without_extra_tools=len(ids)-len(exceptions))


if __name__ == '__main__':
    final = '--complete' in sys.argv[2:]
    print(dump(one(Path(sys.argv[1]),second='two' if final else None,complete=final)))
