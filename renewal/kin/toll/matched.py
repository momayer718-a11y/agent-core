"""Follow C and R without changing either actual placement, conditional on equal scores."""
from collections import Counter
import sys
from . import first, second, world as w, readout as ro, pages, theory as th
from .surface import require,dump


def compare(h1,h2=None):
    d={q['id']:q for q in first.run(h1)['rows']}
    middle={r['id']:r for r in second.read(h1,h2)[1]} if h2 is not None else {}
    pairs=[]
    for b in w.SEEDS:
        for a in 'AB':
            c,r=(d[w.key(b,t+a)] for t in 'CR')
            missing=c['missing'] or r['missing']
            same=c['z']==r['z'] and not missing
            equal=c['score']==r['score'] and not missing
            included=same and equal
            record=dict(b=b,a=a,model=c['model'],c=c['id'],r=r['id'],included=included,same=same,equal=equal,
                        c_action=c['action'],r_action=r['action'],c_score=c['score'],r_score=r['score'],
                        c_local=c['local'],r_local=r['local'],missing=missing)
            if included:
                record['what']='target' if c['same'] else ('H' if c['reference'] else 'other')
                record['switch']=''.join('L' if q['local'] else 'G' for q in (c,r))
                record['taps']=[]
                for q in (c,r):
                    count=th.kept(q['edges'],c['z'])
                    z=dict(marks=count,score=20+count,available=count==4)
                    if middle:
                        y=middle[q['id']]
                        prev=y['tests']['previous']
                        require(prev['supported']==count and y['previous']==c['z'],'matched parent mismatch')
                        z.update(hit=prev['exact'],agree=prev['agreement'],order=y['step'],skip=y['skip'],
                                 by12=y['by12'],shortcut_wins=prev['by12'],action=y['action'])
                    record['taps'].append(z)
            pairs.append(record)
    return pairs


def aggregate(pairs,children=False):
    out={}
    for category in ('all','target','H','other'):
        used=[p for p in pairs if p['included'] and (p['what']==category or category=='all')]
        row=dict(n=len(used),modes=dict(Counter(p['switch'] for p in used)))
        for j,t in enumerate('CR'):
            v=[p['taps'][j] for p in used]
            row[t]=dict(available=sum(k['available'] for k in v),
                        marks=sum(k['marks'] for k in v),outcomes=dict(Counter(k['marks'] for k in v)))
            if children:
                row[t].update(found=sum(k['hit'] for k in v),agree=sum(k['agree'] or 0 for k in v),
                              valid=sum(not k['skip'] for k in v),by12=sum(k['by12'] for k in v),
                              recipe_matches=sum(k['shortcut_wins'] for k in v),
                              both=sum(k['shortcut_wins'] and k['hit'] for k in v))
        if children:
            effect=Counter()
            for p in used:
                x,y=p['taps']
                if x['skip'] or y['skip']:
                    effect['missing']+=1
                    continue
                effect[('CR' if y['hit'] else 'C') if x['hit'] else ('R' if y['hit'] else 'neither')]+=1
                effect['R_more' if x['agree']<y['agree'] else 'C_more' if x['agree']>y['agree'] else 'tie']+=1
            row['changes']=dict(effect)
        out[category]=row
    return out


def note(d):
    pairs=d['pairs']
    x=d['groups']
    v=x['all']
    lines=['# 交换收费的一侧，先找分组与得分都没变的交件','',
           '[提出的时点与范围](../../../fieldnotes/227-equal-split.md) · [36 对的计算](matched.py) · [逐份输入](matched.json) · [全部第一代](FIRST.md)','',
           '相同种子、同一侧、同一型号，两位新人都能从两种工艺里选一个。C 是槽内要付费，R 是全体要付费。这里只固定实际分组和实际得分。这是观察了交件后的筛选，不代表把同一个人送回去重试。','',
           f"36 对中有空交 {sum(r['missing'] for r in pairs)} 对。分组相同 {sum(r['same'] for r in pairs)} 对，得分相同 {sum(r['equal'] for r in pairs)} 对，同时相同 {v['n']} 对。下表按实际交件检查下一代如果照原分组行动的机会。",'',
           '| 同分同组 | 对数 | 全体改槽内 | 槽内改全体 | 都槽内 | 都全体 | C 可满分 | R 可满分 | C 保住对数 | R 保住对数 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    names=dict(all='全部',target='对应目标',H='现成单 H',other='其他')
    for group,m in x.items():
        lines.append(first.tab([names[group],m['n']]+[m['modes'].get(k,0) for k in ('GL','LG','LL','GG')]+[
                               m['C']['available'],m['R']['available'],m['C']['marks'],m['R']['marks']]))
    lines+=['','每次最多保住 4 对。每行最后两列是各自全部对数之和。','',
            '| C | R | C 落定 | R 落定 | 得分 C / R | 同分同组 | 照原分组可得 C / R |',
            '|---|---|---|---|---|---|---|']
    for q in pairs:
        if q['included']:
            tag=names[q['what']]
            offers=' / '.join(str(k['score']) for k in q['taps'])
        else:
            tag='空交' if q['missing'] else '不符合'
            offers='—'
        lines.append(first.tab([ro.pages_for([q['c']],1),ro.pages_for([q['r']],1),q['c_action'] or '放弃',
                                q['r_action'] or '放弃',f"{q['c_score']} / {q['r_score']}",tag,offers]))
    lines+=['','把每一对都列出来，防止只看落定最漂亮的那两份。下一代的实交另计。','']
    return '\n'.join(lines)


def later(d):
    lines=['# 当时分组和得分都相同，下一班会照原样拿起来吗','',
           '[第一代已固定的筛选](MATCHED.md) · [全部比较](matched-later.json) · [全部第二代](SECOND.md)','',
           '观察者把第一代实际选择当作要辨认的分组。分组是否恰好与事前目标一致另列。C 槽内收费，R 全体收费。下表均为独立第二班来访者的实际行为。','',
           '| 条件与种类 | 有效交件 | 可满分复现 | 真的复现 | 平均判断对 / 45 | 行为吻合前两对写法 | 这种写法可复现 | 两者都复现 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    names=dict(all='全部',target='对应目标',H='现成单 H',other='其他')
    for name,entry in d['groups'].items():
        for t in 'CR':
            a=entry[t]
            avg=f"{a['agree']/a['valid']:.2f}" if a['valid'] else '无分母'
            lines.append(first.tab([t+' '+names[name],ro.pct(a['valid'],entry['n']),a['available'],a['found'],
                                    avg,a['by12'],a['recipe_matches'],a['both']]))
    x=Counter(d['groups']['all']['changes'])
    lines+=['',f"两边同时复现 {x['CR']} 对，只有 C 复现 {x['C']} 对，只有 R 复现 {x['R']} 对，两边都没有 {x['neither']} 对，有空交 {x['missing']} 对。45 个判断里，C 多对 {x['C_more']} 次，R 多对 {x['R_more']} 次，相同 {x['tie']} 次。",'',
            '| C | R | 原分组种类 | C 落定 | R 落定 | C 判断对 | R 判断对 | C 写法 | R 写法 |',
            '|---|---|---|---|---|---:|---:|---|---|']
    for q in d['pairs']:
        if q['included']:
            a,b=q['taps']
            lines.append(first.tab([ro.pages_for([q['c']],2),ro.pages_for([q['r']],2),names[q['what']],
                              a['action'] or '放弃',b['action'] or '放弃',a['agree'] or '—',b['agree'] or '—',
                              a['order'],b['order']]))
    lines+=['','全部 45 对都判断相同才是原分组。12 表示把清单前两对和字母靠前的落单工件放在一起。其他写法的两位数是搭配这件的两对序号。','']
    return '\n'.join(lines)


def files(h1,h2=None):
    rows=compare(h1,h2)
    d=dict(pairs=rows,groups=aggregate(rows,h2 is not None))
    if h2 is None:
        return {'matched.json':dump(d)+'\n','MATCHED.md':note(d)}
    return {'matched-later.json':dump(d)+'\n','MATCHED-LATER.md':later(d)}


if __name__=='__main__':
    th.save(files(pages.replay(1),pages.replay(2) if '--later' in sys.argv else None),'--write' in sys.argv)
