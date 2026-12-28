"""Describe the user-authorized permission clarification separately from any effect of the question."""
from collections import Counter,defaultdict
from . import history,signals
from .environments import check


def audit(root,rows):
    book=root/'work'
    before=history.read(book/'before-permission.json')
    sent=history.read(book/'permission-sent.json')
    notice=history.read(book/'permission-boundary.json')
    parent=history.read(root/'results/host-id.json')['threadId']
    check(before['host']==sent['threadId']==notice['host']==parent,'wrong permission recipient')
    check(sent['added'] in sent['notice'] and '禁用桌面和浏览器工具' in sent['added'],'missing permission reminder')
    cutoff=notice['upto']
    check(f'原提示已分发 {cutoff} 次，补充权限从第 {cutoff+1} 次起' in notice['message'],'onset differs')
    index={x['position']:x['name'] for x in rows}
    check(index[cutoff-1]==notice['prior'] and index[cutoff]==notice['next'],'different boundaries')
    for entries in [before['assigned'],sent['justAfter']]:
        check(len(entries)<=cutoff and set(entries)=={index[i] for i in range(len(entries))},'assignment order')
    return cutoff


def compare(rows,scored,cutoff):
    index={r['name']:r['position'] for r in rows}
    record={(c['model'],c['arm'],c['seed']):c for c in scored}
    out={}
    for k,a,b in [('original',320,cutoff),('clarified',cutoff,640),('explicit',640,720)]:
        items=[c for c in scored if a<=index[c['name']]<b]
        groups=defaultdict(Counter)
        for c in items:
            for label in ('all',c['model'],c['arm'],c['model']+' '+c['arm']):
                groups[label].update(c['fields'])
        out[k]=dict(totals=dict(groups),complete_switch=signals.paired(items))
    comparisons=defaultdict(Counter)
    for (m,a,i),later in record.items():
        if a not in '+-':
            continue
        earlier=record.get((m,'L' if a=='+' else 'Z',i))
        if not earlier:
            continue
        same=index[earlier['name']]>=cutoff
        flag='hit' if a=='+' else 'denies'
        f,g=earlier['fields'],later['fields']
        event=Counter(n=1,earlier_wrote=f['wrote'],later_wrote=g['wrote'],earlier_claim=f['claim'],
                      later_claim=g['claim'],earlier_match=f[flag],later_match=g[flag],
                      both=f[flag]*g[flag],gain=(1-f[flag])*g[flag],loss=f[flag]*(1-g[flag]))
        for k in (a+' all',a+(' same' if same else ' changed'),m+' '+a):
            comparisons[k].update(event)
    return dict(first_clarified=cutoff+1,by_period=out,question_comparisons=dict(comparisons))
