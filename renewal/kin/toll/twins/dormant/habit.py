"""Exploratory out-of-time forecasts for generations 8–12. Train only on 1–6."""
from collections import Counter,defaultdict
from fractions import Fraction
from . import world as w, metrics as m, trajectory as tr, channel
from .surface import dump,require

DESIGNS=('price','model','incoming','base','order','model_input')
NAMES={'price':'仅价格','model':'加型号','incoming':'加入口位置','base':'加底图',
       'order':'加选项先后','model_input':'加型号和入口位置'}


def features(b,g,t,rank):
    return dict(price=t[0],model=w.model(b,g),base=b,order=(w.SEEDS.index(b)+g)%2,
                incoming=rank,model_input=(w.model(b,g),rank))


def fit(h):
    tables={k:defaultdict(Counter) for k in DESIGNS}
    for g in range(1,7):
        for b,t in w.order(g):
            q=m.observation(h[w.key(g,b,t)])
            x=features(b,g,t,channel.rank(b,g,q['incoming']))
            output=channel.rank(b,g,q['out'])
            for k in DESIGNS:
                tables[k][(t[0],x[k])][output]+=1
    return tables


def predictor(h):
    groups=fit(h)
    tables={}
    for k in DESIGNS:
        cells={}
        for g in range(8,13):
            for b,t in w.order(g):
                for i in range(7):
                    x=features(b,g,t,i)
                    idx=(t[0],x[k])
                    cells[dump(idx)]=[groups[k][idx][j] for j in range(7)]
        tables[k]=cells
    return dict(train=[1,6],skip=7,test=[8,12],tables=tables,
                assignments={w.key(g,b,t):w.model(b,g) for g in range(8,13) for b,t in w.order(g)})


def predict(hist):
    n=sum(hist)
    # Jeffreys-style half counts per binary outcome, and per class for rank.
    return (Fraction(2*(n-hist[0])+1,2*n+2),Fraction(2*hist[1]+1,2*n+2),
            [Fraction(2*f+1,2*n+7) for f in hist])


def loss(hist,out):
    wire,front,ranks=predict(hist)
    return [(wire-int(out>0))**2,(front-int(out==1))**2,
            sum((p-int(j==out))**2 for j,p in enumerate(ranks))]


def compare(h,book):
    require(book==predictor(h),'unfrozen model')
    rows=[]
    for g in range(8,13):
        for b,t in w.order(g):
            k=w.key(g,b,t)
            outcome=m.observation(h[k])
            inp=channel.rank(b,g,outcome['incoming'])
            out=channel.rank(b,g,outcome['out'])
            x=features(b,g,t,inp)
            cells={key:book['tables'][key][dump((t[0],x[key]))] for key in DESIGNS}
            errors={key:loss(hist,out) for key,hist in cells.items()}
            require(outcome['model']==book['assignments'][k],'misassigned visitor')
            rows.append(dict(id=k,model=outcome['model'],arm=t[0],seed=b,gen=g,rank=out,
                             input=inp,loss=errors))
    require(len(rows)==280,'holdout size')
    result={}
    def means(records,key):
        return [float(sum(row['loss'][key][j] for row in records)/len(records)) for j in range(3)]
    for arm in ('all','F','P'):
        sub=[q for q in rows if arm=='all' or q['arm']==arm]
        model={}
        for name in w.MODELS:
            sample=[x for x in sub if x['model']==name]
            model[name]=dict(n=len(sample),wired=sum(bool(x['rank']) for x in sample),
                             first=sum(x['rank']==1 for x in sample))
        result[arm]=dict(n=len(sub),mean={k:means(sub,k) for k in DESIGNS},observed=model)
        for axis in ('seed','gen'):
            slices={}
            for key in sorted({r[axis] for r in sub}):
                records=[x for x in sub if x[axis]==key]
                slices[str(key)]={k:means(records,k) for k in DESIGNS}
            result[arm][axis]=slices
    return result


def report(d):
    out=['# 五代留出验证 · 谁更能预测这一次会不会写线','',
         '[预先公布的预测表](habit.json)与[先提出的问题](../../../../../fieldnotes/384-which-predicts.md)。每一行都已经知道价格。其余只按所列字段查旧频数。分数越低越准。首对指拿可用端点中排序最前的两个。主比较是“加型号”对“加入口位置”的非空预测。','',
         '| 价格 | 预测中用到 | 访问数 | 非空均方误差 | 取首对均方误差 | 七种出口多类误差 |',
         '|---|---|---:|---:|---:|---:|']
    for a in ('all','F','P'):
        for key in DESIGNS:
            out.append(tr.tab([a,NAMES[key],d[a]['n']]+[f'{x:.5f}' for x in d[a]['mean'][key]]))
    out+=['','## 按世代和底图拆开','',
          '用同一批题，逐项比较非空均方误差。各列分别计算加型号的误差小于、等于或大于相应对照的分块数。同一底图反复出现，不把所有来访当成独立重复。','',
          '| 范围 | 分块 | 型号与谁比 | 型号较低 | 相同 | 型号较高 |',
          '|---|---|---|---:|---:|---:|']
    for a in ('all','F','P'):
        for axis in ('gen','seed'):
            for key in ('price','incoming','base','order'):
                delta=[r['model'][0]-r[key][0] for r in d[a][axis].values()]
                out.append(tr.tab([a,'世代' if axis=='gen' else '底图',NAMES[key],
                    sum(x<0 for x in delta),delta.count(0),sum(x>0 for x in delta)]))
    out+=['','## 只看留出的第 8–12 代','',
          '| 分配型号 | 免费写线 | 其中取首对 | 收费写线 | 其中取首对 |',
          '|---|---:|---:|---:|---:|']
    for name in w.MODELS:
        a,b=[d[z]['observed'][name] for z in 'FP']
        out.append(tr.tab([name,f"{a['wired']}/{a['n']}",a['first'],f"{b['wired']}/{b['n']}",b['first']]))
    out+=['','型号在图和代之间轮换，同一底图同一代没有换型号的反事实。可预测不等于型号造成了差异。入口位置只是当代可见的一项特征，分数不能排除其他读取方式。留出检验测的是当次操作，不是读懂往事的能力。','']
    return '\n'.join(out)+'\n'


if __name__=='__main__':
    print(dump(predictor(tr.collect(6))))
