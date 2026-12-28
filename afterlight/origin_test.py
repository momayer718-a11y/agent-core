"""A sharp in-sample error floor for a deterministic reader denied provenance."""
from collections import defaultdict
from . import world as w,pages
from .surface import require,dump
from .report import sample_link


def sample(h,a):
    g=w.waves(a)[1]
    chosen={}
    for b in w.seeds(a):
        for k in 'KDS':
            inherited=h[w.key(g,b,k)]
            x=inherited['case']
            e=x['incident']
            require(w.consequence(h[w.key(g-1,b,'O')])[k]==e,'not inherited')
            if e==0:
                continue
            supplied=h[w.key(g+2,b,w.ROLES[e])]
            y=supplied['case']
            require(y['incident']==e and x['model']==y['model'] and x['seed']==y['seed']
                    and inherited['view']==supplied['view'] and not w.consequence(supplied),
                    'different physical questions')
            chosen[x['id']]=(True,inherited)
            chosen[y['id']]=(False,supplied)
    return list(chosen.values())


def features(v):
    r=v['case']
    # With a fixed seed, incident and physical body, the whole physical panel is implied.
    require(v['view']==w.sky(r['seed'],2,r['incident']),'unseen variables')
    key=(r['seed'],r['incident'],r['model'])
    t,vv=v['answer'],v['info']
    return (key,(tuple(t['parts']),t['score']),vv['end'],
            (tuple((a['expr'],tuple(a['parts']),a['score']) for a in v['tests']),vv['see'],vv['reject']))


def count(group):
    require(len(group)==len({v['case']['id'] for _,v in group}),'count each visitor once')
    layers=[]
    keys=[(label,v['case']['id'],features(v)) for label,v in group]
    for width in range(1,5):
        cells=defaultdict(lambda: [[],[]])
        for label,k,row in keys:
            cells[row[:width]][int(label)].append(k)
        mixed=[dict(supplied=b,real=a) for b,a in cells.values() if b and a]
        count=sum(min(map(len,sides)) for sides in cells.values())
        require(all(len(cell[0])<=1 for cell in cells.values()) and count==len(mixed),'multiplicity')
        layers.append(dict(classes=len(cells),floor=count,ceiling=len(group)-count,
                           mixed_rows=sum(sum(map(len,r.values())) for r in mixed)))
    mistakes=[r['floor'] for r in layers]
    supplied=sum(not e for e,_ in group)
    require(mistakes[0]==supplied and sorted(mistakes,reverse=True)==mistakes,'non-nested evidence')
    return dict(real=len(group)-supplied,supplied=supplied,total=len(group),layers=layers,conflicts=mixed)


def render():
    a=sample(pages.replay(1),1)
    b=sample(pages.replay(2),2)
    groups=[a,b,a+b,[v for v in a+b if v[1]['case']['incident']==1]]
    rows=list(map(count,groups))
    require(rows[-1]['real']==18 and rows[2]['real']==93,'cohort scope')
    lines=['# 没有交接记录，最多能认出多少份来自前人','',
        '[提出时间与规则](../fieldnotes/464-a-reader-with-no-provenance.md) · [例子](../fieldnotes/463-without-a-parent.md) · '
        '[计算](origin_test.py) · [逐层计数](origin_test.json)','',
        '第二代的 K、D、S 里保留所有真实收到非零输入的人。每种时钟和输入再放入一位由主持直接施加相同条件的访客。'
        '同一探针只放一次。两边型号、时钟、输入、顺序和全部可预演位置一致。'
        '去掉来源、分支、编号、联系记录、到达时间及其输出。判断每份是前人造成还是直接施加。','',
        '设相同信息下真实交接有 m 份，直接给定有 n 份。只凭这些信息，对这一类只能全部判成同一来源。'
        '因此最少误判 min(m,n) 份。每类选人数多的一边就能达到这个下限。'
        '下面各栏逐步增加信息，填写在整批里至少判错的份数。','',
        '| 名单 | 真实交接 | 直接施加 | 合计 | 已知全套当前条件 | 加上落点和产量 | 再加动作词 | 再加预演与次数 | 最多能判对 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for title,q in zip(('探索','留出','两批','两批中输入 1'),rows,strict=True):
        lines.append('| '+' | '.join(map(str,[title,q['real'],q['supplied'],q['total'],
            *(x['floor'] for x in q['layers']),q['layers'][-1]['ceiling']]))+' |')
    lines+=['','最后一层包含有序有效预演的动作词、位置、产量，以及读取和拒绝次数。'
            '没有说所有底层命令或思考过程一致。混合类里即使允许查阅当钟所有可能的当下输入和预演数值，'
            '也没有新线索。若提供真实交接，问题本身就变了。','',
            '## 最后一层仍有两种来历的全部记录','',
            '每行只有一个独立探针。表中的“一样”只按上述可用信息判断。','',
            '| 直接施加 | 有前驱且当前记录一样 | 本行至少错几份 |','|---|---|---:|']
    for r in rows[2]['conflicts']:
        lines.append(f"| {sample_link(r['supplied'][0])} | "+'、'.join(map(sample_link,r['real']))+' | 1 |')
    lines+=['','该问题是在看到实例之后提出的。这里假设读者已经知道每类人数，用最有利的取舍给出上界。'
            '没有训练分类器，也不预测一个陌生人在新环境里的准确率。'
            '一处当前记录相同，并不自动意味着它曾有过相同的前因。']
    return {'PROVENANCE.md':'\n'.join(lines)+'\n','origin_test.json':dump(rows)+'\n'}
