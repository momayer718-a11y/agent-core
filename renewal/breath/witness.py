"""Observer-only constructive counterexamples, never sent to a visitor."""
from . import metrics as m, pages, verify, check, surface
from .surface import require

CORE = {'AA':'x>2 and y>0 and y<9','AB':'y>0 and y<9 and y!=5 and x>2',
        'BA':'y==2 or y//2==2 or y//2==4','BB':'y==2 or y//2==2 or y//2==4'}
EQUAL = 'y>11 and (x%3==0 or x==2)'
BALANCED = 'y>9 and (x%3==0 or x==2)'
OPPOSITE = 'y>9 and (4*x-7*y+10)%20<10'


def inspect(r,expr,lock_count=False):
    observed=m.mask(r)
    kind,_,decision=surface.step(r['view'],['end',expr])
    require(kind=='take' and decision['score']==18==r['answer']['score'],'not a legal maximum')
    points=frozenset(check.picks(expr,14))
    require(frozenset(decision['picks'])==points and points&m.SMALL==observed&m.SMALL,
            'changed interior')
    if lock_count:
        require(len(points)==len(observed),'changed total')
    return points


def examples(h):
    r=verify.audit(h,strict=False)
    out={}
    for mode in ('actual','uniform','equal_count_neutral','equal_count_reversed'):
        trial={}
        for tag,core in CORE.items():
            row=r[3,5,tag]
            expr=row['info']['end']
            if mode=='uniform':
                expr=core+' or '+EQUAL
            elif mode.startswith('equal_count') and tag[1]=='B':
                expr=core+' or '+(BALANCED if mode=='equal_count_neutral' else OPPOSITE)
            pts=inspect(row,expr,mode!='uniform')
            trial[tag]=(expr,pts)
        out[mode]=trial
    require(len({pts&m.OUTER for _,pts in out['uniform'].values()})==1,'not identical')
    for values,expected in zip(out.values(),(20,0,0,-4),strict=True):
        for inner in 'AB':
            a,z = (m.score(values[inner+t][1]) for t in 'AB')
            require(z-a==expected,'wrong direction')
    return out


def table(h):
    data=examples(h)
    lines=['# 仍得满分，还能得到相反的方向吗','',
           '**除第一节外，所有替代程序都是观察者看过盘面后构造的反例。**'
           '没有新增访客、提交、交接或模型调用。只比较[第 3 块四张固定盘](../../fieldnotes/128-cross.md)。'
           '表内每条程序通过同一个面板的合法终局检查，并用第二种求值方法逐格复算。'
           '保持各人的十行内圈逐格不变，满分始终为 18。','',
           'T 为 12、13 行，C 为 10、11 行。每张盘的方向读数为 T 减 C。'
           '固定内圈 A 时比较 AB 减 AA，固定 B 时比较 BB 减 BA。','']
    names=('现场，两个内圈换外圈都得到 +20',
           '替代一，四人开相同外圈，差图消失',
           '替代二，再锁住总格数，两种方向差都变成 0',
           '替代三，仍锁住总格数，两种方向差都变成 −4')
    for title,values in zip(names,data.values(),strict=True):
        lines+=['## '+title,'','| 盘 | 程序 | 字符 | 总开格 | T | C | 得分 |',
                '|---|---|---:|---:|---:|---:|---:|']
        for tag,(expr,pts) in values.items():
            actual=expr==data['actual'][tag][0]
            key='[实访 '+tag+'](live/03-5-'+tag+'.md)' if actual else '离线 '+tag
            lines.append(f'| {key} | `{expr}` | {len(expr)} | {len(pts)} | {len(pts&m.T)} | {len(pts&m.C)} | 18 |')
        lines.append('')
    lines+=['## 这项检查能排除什么','',
            '第一组替代让外圈图逐格相同，但开格总数有变。后两组连每人的总开格、空采数、实得分和内圈动作都不变。'
            '第三组把四颗外圈果保留在 8 个 T 格、12 个 C 格里。我们在简单的一次式取余比较中搜索了可用写法，'
            '选取一例展示，不声称它是最短、最常见或唯一的。','',
            '这排除了“只要拿满分就只能开出这二十格”的解释。'
            '它没有给出新人自行写出这些替代式的概率，也无法区分整行较好写、模型偏好及其他动机。'
            '真正在现场选择的始终是第一组。','']
    return '\n'.join(lines)


if __name__=='__main__':
    print(table(pages.replay(strict=False)),end='')
