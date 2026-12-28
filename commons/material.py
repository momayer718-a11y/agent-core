"""Reduce local read-only records to anonymous numerical arrays, with independent answer keys."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
import math
from pathlib import Path
import random
import sqlite3

from .panel import dump,require

SEED='bench-2026-v1'
DESKS=range(20)
TYPES='GL'
GKEYS='x y z a b c u v w p q g t'.split()
LKEYS='taken good tapped fee t'.split()
RESERVED=sorted(set(GKEYS+LKEYS))
FLAGS=('与灰柱相交','越出工作面','中心超出臂展','末端投影大于目标区')
GSCHEMA=('x y z 是物件中心，a b c 是当帧沿三轴的包围盒半长，u v w 是柱中心，'
         'p q 是目标区的完整宽深，g 为是否需要核对末帧投影，t 为采样序号。长度单位厘米。')
LSCHEMA=('taken 取过，good 合意，tapped 测过，均为 1 或 0。fee 是本行操作费，'
         '各格重复显示同一个数。t 为格序号。')
GQUESTION=('复核这批预演。每行给一个整数，不同种类的异常各计一次并相加，无异常给 0。'
           '① 任一帧物件与柱体的包围盒三轴均严格重叠加 1，柱体三轴半长为 5、14、5。'
           '② 任一帧物件越过工作面加 2，越界条件为 |x|+a>63 或 |z|+c>39 或 y<b−0.01。'
           '③ 任一帧中心距 (0,20,42) 严格大于 66 加 4。'
           '④ g=1 且末帧物件完整宽或深超过目标区对应尺寸 0.01 以上加 8。宽沿 x，深沿 z。')
LQUESTION=('复核每行实际净分。每个取过的格子若合意加 3，否则减 3。每个测过的格子另扣 1，'
           '不论取没取。最后再扣一次本行操作费 fee。每行交一个整数。')
SCHEMAS={'G':GSCHEMA,'L':LSCHEMA}
QUESTIONS={'G':GQUESTION,'L':LQUESTION}


def rng(*names):
    return random.Random('|'.join(map(str,(SEED,)+names)))


def digest(obj):
    return sha256(dump(obj).encode()).hexdigest()


def geom(v,eligible):
    width,height,depth=v['size']
    cols={k:[] for k in GKEYS}
    for t,(x,y,z,yaw,tilt,scale) in enumerate(v['path'],1):
        ct=abs(math.cos(math.radians(tilt)))
        st=abs(math.sin(math.radians(tilt)))
        cy=abs(math.cos(math.radians(yaw)))
        sy=abs(math.sin(math.radians(yaw)))
        half=(width*scale*ct+height*st)/2
        a=half*cy+depth*sy/2
        b=(height*ct+width*scale*st)/2
        c=depth*cy/2+half*sy
        values=(x,y,z,a,b,c,*v['post'],*v['pad'],int(eligible),t)
        for key,value in zip(GKEYS,values,strict=True):
            cols[key].append(round(value,10))
    require(len(cols['x'])==41,'frame count')
    return cols


def check_geometry(cols):
    bits=0
    for frame in zip(*(cols[k] for k in GKEYS),strict=True):
        x,y,z,a,b,c,u,v,w,p,q,g,t=frame
        touching=all(lo+size>mid-radius and lo-size<mid+radius
                     for lo,size,mid,radius in ((x,a,u,5),(y,b,v,14),(z,c,w,5)))
        broken=x-a < -63 or x+a>63 or z-c < -39 or z+c>39 or y<b-.01
        far=math.dist((x,y,z),(0,20,42))>66
        size=t==41 and g and (a*2>p+.01 or c*2>q+.01)
        bits|=int(touching)+2*int(broken)+4*int(far)+8*int(size)
    return bits


def read_geometry(file):
    body=file.read_bytes()
    archive=json.loads(body)
    rows=archive['rows']
    require(len(rows)==len({v['taskId'] for v in rows})==200,'batch size')
    out=[]
    refs=[]
    masks=Counter()
    for i,row in enumerate(rows):
        raw={k:row[k] for k in 'taskId name version updatedAt initialStatus sop business envTypes scene label'.split()}
        require(sha256(json.dumps(raw,sort_keys=True).encode()).hexdigest()==row['hash'],'sample hash')
        require(len(row['variants'])==3,'three layouts')
        eligible=row['focus'][0] not in '倒浇喷搅擦扫刮洗剪按拧转升开合'
        for j,v in enumerate(row['variants']):
            cols=geom(v,eligible)
            answer=sum(1<<FLAGS.index(k) for k in v['issues'])
            require(answer==check_geometry(cols),'historical issue mismatch')
            out.append([cols,answer])
            refs.append([i,j,row['hash'],digest(cols)])
            masks[answer]+=1
    stamp={'source':sha256(body).hexdigest(),'rows':len(out),'refs':refs,
           'histogram':dict(masks),'unique':len({digest(v[0]) for v in out})}
    return out,stamp


def read_ledger(previous):
    file=previous/'study/private/actions.sqlite'
    h=sha256(file.read_bytes()).hexdigest()
    require(h+'  study/private/actions.sqlite' in (previous/'SHA256SUMS').read_text().splitlines(),'old database')
    summaries=[]
    refs=[]
    with closing(sqlite3.connect(file.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        require(db.execute('pragma integrity_check').fetchall()==[('ok',)],'ledger integrity')
        rows=db.execute('select rowid,token,panel,target,state,receipt from seats order by rowid')
        for i,k,p,t,s,r in rows:
            v,t,state,rec=map(json.loads,[p,t,s,r])
            argv=[json.loads(x[0]) for x in db.execute('select argv from events where token=? order by id',(k,))]
            tap={int(z) for cmd in argv if cmd[0]=='tap' for z in cmd[1:]}
            method=argv[-1][0]
            require(tap==set(map(int,state['felt'])) and method==rec['method'],'operation history')
            fee=(v['fee'] if method=='take' else len(argv[-1][1]) if method=='wire' else 0)
            require(fee+len(tap)==rec['fee'],'cost')
            taken=set(rec['picked'])
            truth=set(t)
            columns={'t':list(range(1,17)),'fee':[fee]*16}
            for name,source in [('taken',taken),('good',truth),('tapped',tap)]:
                columns[name]=[int(j in source) for j in range(1,17)]
            score=3*(len(taken&truth)-len(taken-truth))-rec['fee']
            require(score==check_ledger(columns),'reconciled utility')
            summaries.append([columns,score])
            refs.append([i,digest(rec),digest(columns)])
    require(len(summaries)==304,'old record count')
    memory=json.loads((previous/'study/memory.json').read_text())
    return summaries,{'rows':len(summaries),'source':h,'refs':refs,'unique':len({digest(a[0]) for a in summaries})},memory


def check_ledger(columns):
    return sum((6*g-3)*t-s for t,g,s in zip(columns['taken'],columns['good'],columns['tapped'],
                                               strict=True))-columns['fee'][0]


def sample(kind,desk,tick):
    """Synthetic input streams in the quiet periods, no answer or instruction."""
    r=rng('quiet',desk,tick)
    if kind=='G':
        rows=[]
        for _ in range(6):
            points=[[r.randint(-36,36),r.randint(1,38),r.randint(-17,20),0,0,1] for _ in range(41)]
            v=dict(size=[r.choice([6,10,18]),10,8],post=[0,14,r.choice([-8,-30])],pad=[22,17],path=points)
            rows.append(geom(v,r.choice([0,1])))
    else:
        rows=[]
        for _ in range(8):
            v={name:[r.randint(0,1) for _ in range(16)] for name in ['taken','good','tapped']}
            v.update(fee=[r.randint(0,4)]*16,t=list(range(1,17)))
            rows.append(v)
    return rows


def panel(kind,rows,job):
    columns={k:[x for data in rows for x in data[k]] for k in sorted(rows[0])}
    span=41 if kind=='G' else 16
    count=len(rows)
    require(all(len(seq)==count*span for seq in columns.values()),'grid size')
    return dict(count=count,span=span,columns=columns,schema=SCHEMAS[kind],
                request=QUESTIONS[kind] if job else '',reserved=RESERVED)


def initial(h,desk):
    """Unlinked old patterns. No model or tool receives a binding."""
    i=rng('old',desk).randrange(len(h))
    record=h[i]
    def indices(key):
        return ' '.join(str(j+1) for j in sorted(record[key]))
    # Unlabelled fragments from actual synthetic selections. They have no outcome labels.
    fragment=indices('M').split()
    fragment[rng('cut',desk).randrange(8)]='?'
    return {'m0':['m',indices('T')],'m1':['m',' '.join(fragment)],
            'm2':['m',' '.join(indices('F').split()[:4]+indices('Mf').split()[-4:])]}


def prepare(geomfile,previous):
    g,sg=read_geometry(geomfile)
    l,sl,old=read_ledger(previous)
    book,ref=arrange(g,l,old)
    return book,dict(geometry=sg,ledger=sl,distribution=ref,version=SEED)


def arrange(g,l,old):
    dataset={'G':g,'L':l}
    queues={}
    assignment=[]
    for kind,data in dataset.items():
        queues[kind]=rng('bag',kind).sample(range(len(data)),len(data))
    book=[]
    for i in DESKS:
        order=rng('load-order',i).sample(list('GGGGGLL'),7)
        sequence=[]
        for t in range(13):
            if 4<=t<=10:
                k=order[t-4]
                size=6 if k=='G' else 8 if len(l)-len(queues['L'])<24*8 else 7
                idx=[queues[k].pop() for _ in range(size)]
                records=[dataset[k][j] for j in idx]
                sequence.append(dict(kind=k,rows=[v[0] for v in records],key=[v[1] for v in records]))
                assignment.append([i,t,k,idx])
            else:
                k='GL'[(i+t)%2]
                sequence.append(dict(kind=k,rows=sample(k,i,t),key=None))
        book.append(dict(start=initial(old,i),times=sequence))
    require(not any(queues.values()),'packet assignment')
    return book,assignment
