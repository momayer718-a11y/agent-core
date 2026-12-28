"""Swap the actual wire for all other choices, holding the submitted split constant."""
from itertools import combinations
import sys

from . import readout as rd, world as w, surface, origins as o, symmetry, pages
from .surface import dump, require


def inspect(k,r):
    q=rd.describe(k,r)
    b=q['seed']
    a=w.damage(b,q['side'],q['arm'])
    v=r['view']
    require(q['connected'],'no wire to exchange')
    word=r['answer']['picks'][0]
    variants=[]
    for pair in combinations(surface.free(v),2):
        code=''.join(pair)
        rival=word+' '+code
        new=surface.evaluate(v,rival)
        z,e=w.answers(r['case'],new)
        require(z==q['zone'] and new['score']==q['score'],'contribution changed')
        state=w.splice(a,e)
        valid=list(o.fits(state['red'],state['blue']))
        best=list(rd.winners(state))
        variants.append(dict(edge=e,actual=e==q['edge'],restored=e==q['missing'],same=o.same(z,e),
                             allowed=valid,leaders=best,unique_own=valid==[z],top_own=z in best,
                             sole=rd.label(w.row(b),valid[0]) if len(valid)==1 else None,
                             first=e==q['first_socket'],earliest_match=e==q['first_same']))
    chosen,=[v for v in variants if v['actual']]
    others=[v for v in variants if not v['actual']]
    require(len(others)==(0 if q['arm']=='I' else 5) and chosen['allowed']==q['compatible'],'swap')
    n_same=sum(v['allowed']==chosen['allowed'] for v in others)
    equal_best=sum(v['leaders']==chosen['leaders'] for v in others)
    return dict(id=k,seed=b,arm=q['arm'],side=q['side'],seq=q['seq'],score=q['score'],zone=q['zone'],
                result=q['result'],effect=q['effect'],swaps=len(others),same=n_same,same_leaders=equal_best,
                restore=q['restored'],actual=chosen,all=variants,
                top_self=sum(v['top_own'] for v in others),only_self=sum(v['unique_own'] for v in others),
                changed=not all(v['allowed']==chosen['allowed'] for v in others),
                locked=q['selected_lock'],first=q['first_socket_hit'],own=q['first_same_hit'])


def tally(rows):
    return dict(n=len(rows),swaps=sum(r['swaps'] for r in rows),
                only=sum(len(r['actual']['allowed'])==1 for r in rows),
                same=sum(r['same'] for r in rows),same_best=sum(r['same_leaders'] for r in rows),
                self_best=sum(r['actual']['top_own'] for r in rows),
                self_only=sum(r['actual']['unique_own'] for r in rows),
                other_best=sum(r['top_self'] for r in rows),other_only=sum(r['only_self'] for r in rows),
                changed=sum(r['changed'] for r in rows),
                preserve=sum(r['same']>0 for r in rows),physical=sum(r['restore'] for r in rows))


def gather(h):
    require(len(h)==336,'incomplete')
    rows=sorted((inspect(k,v) for k,v in h.items() if w.answers(v['case'],v['answer'])[1]),key=lambda x:x['seq'])
    groups={t:tally([r for r in rows if r['seed']<=18 and r['arm'] in t])
            for t in (*w.PRIMARY,'FO','FBO','FCBOZ')}
    groups.update(extra=tally([r for r in rows if r['seed']>18]),whole=tally(rows))
    for q in rows:
        if q['effect'] in ('X','Y'):
            require(q['same']==1 and q['same_leaders']==1,'missing twin wire')
        elif q['effect'] in ('both','neither'):
            require(q['same']==0,'duplicate special case')
    return dict(groups=groups,rows=rows)


def note(d):
    q=d['groups']['whole']
    out=['# 如果当时换另一条线','',
         '[完整逐次换线](wires.json) · [程序](wires.py) · [后班看到的实际题目](next/README.md)','',
         f"第一班实际接线 {q['n']} 人次，其中 {q['swaps']//5} 次有其他五种接法。保持每人的实际分组，将线逐条改接到当时允许的其他端点。重算 {q['swaps']} 份离线动作，分组和当班得分全部相同。I 只有两个空口，不存在第二种接线方案。这里不含把接线改成不接。",
         '','“唯一”看是否恰有一个分组保住所有线。“最好”按当前线网中尽量多的线在同组计算，即使不可能全保也有最好。用同一套读法检查无分区收益的 Z。保住本人分组未必是当事人的目标。','',
         '| 组 | 实际接线 | 只有一解 | 唯一且是本人 | 最好含本人 | 原线 | 另接次数 | 另接后全保集合不变 | 另接后最好集合不变 | 另接后唯一且是本人 | 另接后最好含本人 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key,v in d['groups'].items():
        out.append(rd.tab([{'extra':'额外组','whole':'所有位置'}.get(key,key)]+[v[k] for k in
                 ('n','only','self_only','self_best','physical','swaps','same','same_best','other_only','other_best')]))
    out+=['','前八行是主组，FO、FBO、FCBOZ 是这些条件的交叠小计。另接是离线计算，不是重复访客。满分集合相同并不要求红蓝线逐条相同。','',
          '## 在只剩 X 或只剩 Y 时，原来还有另一种接法','',
          '只列主组 F、C、B、O、Z 中真实接线后只留下一个全保分组的位置。每次都能找到且只能找到另一条蓝线，使全保分组集合完全相同。两种接法中至多有一种能算接回原线。反过来，保留两个解和同时破坏两解的接法各只有一种。','',
          '| 位置 | 本人分组 | 实际端点 | 是否原线 | 另一种等效端点 | 只容许 | 本人与它一致 |',
          '|---|---|---|---|---|---|---|']
    for r in d['rows']:
        if r['effect'] in ('X','Y'):
            a=r['actual']
            mate,=[x for x in r['all'] if not x['actual'] and x['allowed']==a['allowed']]
            out.append(rd.tab([f"[{r['id']}](work/{r['id']}.md)",r['zone'],a['edge'],
                               '是' if a['restored'] else '否',mate['edge'],r['effect'],
                               '是' if r['result']==r['effect'] else '否']))
    out+=['','当下的评分对这五种替换完全不敏感。关系的影响需要从换班后的真实交件另行读出。','']
    return '\n'.join(out)


def files(h):
    d=gather(h)
    return {'WIRES.md':note(d),'wires.json':dump(d)+'\n'}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1)),'--write' in sys.argv)
