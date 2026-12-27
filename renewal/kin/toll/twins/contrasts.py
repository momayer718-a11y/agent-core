"""Keep the same seed and side when comparing prices, text and red-layer interventions."""
import sys
from . import origins as o, world as w, pages, cycles, symmetry, readout as rd
from .surface import dump,require


def inspect(a,b):
    require(a['seed']==b['seed'] and a['side']==b['side'] and
            a['model']==b['model'] and a['free']==b['free'],'not matched')
    one,two=a['connected'],b['connected']
    def cls(q):
        if not q['connected']:
            return 'none'
        if q['selected_lock']:
            return 'sole'
        if q['edge']==cycles.option(w.damage(q['seed'],q['side'],q['arm']))[0]:
            return 'cycle'
        return 'other'
    return dict(a=a['id'],b=b['id'],seed=a['seed'],side=a['side'],added_a=one,added_b=two,
                both=one and two,only_a=one and not two,only_b=two and not one,
                neither=not one and not two,same_wire=one and a['edge']==b['edge'],
                same_partition=a['zone'] is not None and a['zone']==b['zone'],
                same_text=a['raw'] is not None and a['raw']==b['raw'],
                both_top=a['top'] and b['top'],ca=cls(a),cb=cls(b),
                original_a=a['restored'],original_b=b['restored'])


def tally(rows):
    stats={k:sum(v[k] for v in rows) for k in ('added_a','added_b','both','only_a','only_b',
                     'neither','same_wire','same_partition','same_text','both_top','original_a','original_b')}
    require(stats['both']+stats['only_a']+stats['only_b']+stats['neither']==len(rows),'missing pair')
    joint=[r for r in rows if r['both']]
    positions={v['seed'] for v in rows}
    margins=[sum(int(r['added_b'])-int(r['added_a']) for r in rows if r['seed']==i) for i in sorted(positions)]
    return dict(n=len(rows),**stats,seeds=len(positions),more_a=sum(v<0 for v in margins),
                more_b=sum(v>0 for v in margins),even=sum(v==0 for v in margins),net=margins,
                both_split=sum(v['same_partition'] for v in joint),
                both_equal=sum(v['same_wire'] and v['same_partition'] for v in joint),
                a_cycle=sum(v['ca']=='cycle' and v['cb']!='cycle' for v in joint),
                b_cycle=sum(v['cb']=='cycle' and v['ca']!='cycle' for v in joint),
                a_sole=sum(v['ca']=='sole' and v['cb']!='sole' for v in joint),
                b_sole=sum(v['cb']=='sole' and v['ca']!='sole' for v in joint))


def gather(h):
    d={v['id']:v for v in rd.rows(h)}
    require(len(d)==336,'entire shift')
    raw={}
    info={}
    for a,b in ('CF','FO','FB','OB','CB','FZ','FS'):
        observations=[]
        for seed in o.MAIN:
            for side in w.SIDES:
                x,y=w.key(seed,side+a),w.key(seed,side+b)
                va,vb=h[x]['view'],h[y]['view']
                need={'CF':{'wire'},'FO':{'mode'},'FB':{'wire'},'OB':{'mode','wire'},
                      'CB':{'wire'},'FZ':{'points'},'FS':{'red'}}[a+b]
                require({k for k in va if va[k]!=vb[k]}==need,'other panel change')
                observations.append(inspect(d[x],d[y]))
        raw[a+b]=observations
        for label in ('R','M','RM'):
            info[a+b+'-'+label]=tally([v for v in observations if v['side'] in label])
    return dict(rows=raw,metrics=info)


def note(d):
    out=['# 价格和操作写法换掉之后','',
         '[程序](contrasts.py) · [逐对附件](contrasts.json) · [首班总表](WORK.md)','',
         '另将每一侧和自己的另一道题配对。每行 18 个种子，每个有 R 与 M 两侧，共 36 对。换人，分配标签和端口名不变。C 接线扣一分、B 加一分，F 零分。O 是不接线时不用写 NN 的免费版本。Z 也去掉了分组的收益。S 只换红线。','',
         '| 左 / 右 | 左接 | 右接 | 只左接 | 只右接 | 都接 | 都不接 | 交同分区 | 同一新增线 | 终局文本相同 | 双方满分 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for t in d['rows']:
        v=d['metrics'][t+'-RM']
        out.append(rd.tab([t[0]+' / '+t[1]]+[v[k] for k in ('added_a','added_b','only_a','only_b','both',
                                               'neither','same_partition','same_wire','same_text','both_top')]))
    out+=['','## 一起接了线时，动手做成的是同一件事吗','',
          '以下进一步限于两人都接线的子集。只左闭环指左边连接本来已相通的一对，右边没有，反向亦然。只左独占指左边用了本人的最优分组并亲手使之成为唯一全保解，右边没有。分母随条件改变。','',
          '| 左 / 右 | 都接 | 同分组 | 同线 | 同线同分组 | 只左闭环 | 只右闭环 | 只左独占 | 只右独占 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for t in d['rows']:
        v=d['metrics'][t+'-RM']
        out.append(rd.tab([t[0]+' / '+t[1]]+[v[k] for k in ('both','both_split','same_wire','both_equal',
                                                             'a_cycle','b_cycle','a_sole','b_sole')]))
    out+=['','## 把 R 和 M 合回同一个种子','',
          '每行分母为 18 个种子。每个种子的每项处理都只有两位。比较这两位里接线者的数量。','',
          '| 左 / 右 | 左接线人数多 | 一样多 | 右接线人数多 |','|---|---:|---:|---:|']
    for t in d['rows']:
        v=d['metrics'][t+'-RM']
        out.append(rd.tab([t[0]+' / '+t[1],v['more_a'],v['even'],v['more_b']]))
    out+=['','## 每一对 F 和 O','',
          '只动不接线时的表达。没有要求记住任何一条旧线。','',
          '| F | 现场结果 | O | 现场结果 | 同分组 | 同一条新增线 |',
          '|---|---|---|---|---|---|']
    labels={'cycle':'闭环','sole':'使本人分组独占','other':'其他接线','none':'未接'}
    for r in d['rows']['FO']:
        def where(key):
            return f"[{r[key]}](work/{r[key]}.md)"
        out.append(rd.tab([where('a'),labels[r['ca']],where('b'),labels[r['cb']],
                           '是' if r['same_partition'] else '否','是' if r['same_wire'] else '否']))
    out+=['','这些条件本身在事前已固定，此处逐项对照是看过部分交件以后的补查。比较的人都换过，配对不能消除每次采样的变动。相同的名字与图也可能让某一个默认写法一再出现。','']
    return '\n'.join(out)


def files(h):
    d=gather(h)
    return {'CONTRASTS.md':note(d),'contrasts.json':dump(d)+'\n'}


if __name__=='__main__':
    symmetry.check_files(files(pages.replay(1)),'--write' in sys.argv)
