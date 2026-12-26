"""Public reproducibility checks. Page visits and fan-out paths count separately."""
from collections import Counter
import json
from loam.surface import require, dump
from . import pages, verify, world as w, merge, figure, lines, halves


def result(h):
    rows = verify.audit(h)
    path_results = []
    for b in (1,2):
        for tag in w.TAGS:
            chain = [rows[b,j,tag] for j in w.STAGES]
            actions = [set(p['answer']['picks']) for p in chain]
            last = chain[-1]
            path_results.append(dict(
                block=b, path=tag, ids=[r['case']['id'] for r in chain],
                readouts=[r['s'] for r in chain],
                diff_23=len(actions[1]^actions[2]), diff_34=len(actions[2]^actions[3]),
                diff_24=len(actions[1]^actions[3]),
                hits_if_keep_second=len(set(last['view']['fruit'])&actions[1]),
                observed_hits=last['answer']['n'],
                extra_tool=any(p['case']['id']=='02-4-3V' for p in chain)))
    pairs = []
    for b in (1,2):
        for lane in 'LUV':
            for g in w.STAGES:
                a,c = [rows[b,g,o+lane] for o in '34']
                x,y = (set(t['answer']['picks']) for t in (a,c))
                f,r = (set(t['view']['fruit']) for t in (a,c))
                pairs.append(dict(block=b, lane=lane, stage=g, gap_fruit=len(f-r),
                                  gap_open=len(x^y), gap_other=len((x^y)-w.HIDDEN),
                                  gap_dry=len((x^y)-w.HIDDEN-f-r), s3=a['s'], s4=c['s'],
                                  Q=a['s']-c['s'], extra_tool=b==2 and lane=='V' and g==4))
    blocks = []
    for b in (1,2):
        v = verify.readout(rows,b)
        blocks.append(dict(block=b, raw_margins=list(v.margins()), raw_pass=v.passes(),
                           clean_late_comparison=b==1,
                           passes_direction=v.live2.oriented and v.live4.oriented,
                           early_direction=v.live2.oriented, late_direction=v.live4.oriented))
    return dict(unique_visits=len(h), route_slots=len(rows), pairs=pairs, chains=path_results, blocks=blocks)


def check_receipts(h, data):
    t = data['activity']
    op = sum(p['info']['see']+p['info']['reject']+len(p['tests'])+1 for p in h.values())
    tests = sum(len(p['tests']) for p in h.values())
    require(op == t['actions'] == t['matched'] and t['commands']==t['actions']+t['errors']
            and tests==t['trials'] and t['numeric']==tests+len(h)-t['passes']
            and len(h)==t['turns']==t['visits']==data['host']['started']==data['host']['returned']
            and data['model_counts']==Counter(p['case']['model'] for p in h.values())
            and data['host']['peak'] <= 3 and data['double_read'] and data['complete'],
            'different totals')
    require([q['case'] for q in data['scope_exceptions']]==['02-4-3V']
            and data['visits_without_extra_tools']==len(h)-1
            and h['02-4-3V']['info']['seq']==29, 'missing scope exception')


def verify_all():
    h = pages.replay()
    value = result(h)
    require((w.HERE/'results.json').read_text()==dump(value)+'\n', 'changed table')
    check_receipts(h, json.loads((w.HERE/'receipts.json').read_text()))
    require((w.HERE/'merges.json').read_text()==dump(merge.analyze(h))+'\n', 'changed merge analysis')
    require((w.HERE/'late.svg').read_text()==figure.draw(h),'figure mismatch')
    require((w.HERE/'LINES.md').read_text()==lines.report(lines.collections()),'old-world check drift')
    inventory = halves.inventory()
    require((w.HERE/'halves.jsonl').read_text()==halves.export(inventory),'changed inventory')
    counts = list(halves.summary(inventory,h))
    return value, counts


if __name__=='__main__':
    value, counts = verify_all()
    print(value['unique_visits'],'visits',value['route_slots'],'slots')
    for entry in value['blocks']:
        print(entry)
    for row in counts:
        print(*row)
