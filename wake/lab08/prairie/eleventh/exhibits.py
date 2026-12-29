"""Play out the recorded cases, including physical cuts at their actual times."""
from independent import (read,move,available,without,put,parse,numbers,union,
                         ACCESS,EDGES,STAMP,LAST,SITES)
from check_rounds import compare


def start(b,L):
    first,u = move(tuple(sorted((0,0)+b)),2)
    next_stock,v = move(first,21)
    old = (0,)*(L-2)+(u,v)
    g = union(old)
    assert u==STAMP[2] and v==LAST and not ACCESS[u]&1
    assert available(next_stock,g) and not available(next_stock,g & ~u)
    crossed = move(next_stock,1)[0]
    # Manual replacement after the initial block has exactly the same effect.
    crane = put(without(next_stock,0),1)
    held = without(crossed,1)
    assert crossed==crane and put(held,0)==next_stock
    stock = [next_stock,crossed,put(held,2),put(held,3),held,crane]
    return [(cars,old) for cars in stock]


def day(state,job):
    x,tracks = state
    y,stamp = move(x,job)
    return y,tracks[1:]+(stamp,)


def counts(cars):
    return ' '.join(str(cars.count(i)) for i in SITES)


def road(track):
    return ' '.join(f'{u}{v}' for (u,v),e in EDGES.items() if union(track)&e) or '-'


LABEL = ['blocked','live','wrong2','wrong3','dock','same_site','cut13']


def detail(b,L,word,title=''):
    states = start(b,L)
    steps = []
    entries = []
    on = 1
    loss = gain = other_loss = other_gain = 0
    for t,j in enumerate((None,)+word):
        if t:
            states = [day(s,j) for s in states]
            assert states[1]==states[5]
            u,v,w = [states[i][1][-1] for i in (0,1,4)]
            if v and not w:
                if not steps and j==13:
                    # Keep the actual print, remove one car at 3.
                    cars,tracks = states[1]
                    states.append((without(cars,3),tracks))
                steps.append((j,t))
            if len(states)==7:
                assert states[4][0]==states[6][0]
            assert not w or (u and v)
            loss += bool(u and not v)
            gain += bool(v and not u)
            A,B = [ACCESS[union(z[1])] for z in states[:2]]
            on &= B & 1
            other_loss += (A & ~B & ~1).bit_count()
            other_gain += (B & ~A & ~1).bit_count()
        if title:
            for i,(cars,tracks) in enumerate(states):
                g = union(tracks)
                entries.append((title,L,t,'-' if not t else f'{j:02}',LABEL[i],
                                '-' if not t else int(bool(tracks[-1])),counts(cars),
                                road(tracks),ACCESS[g]&1,available(cars,g),
                                available(cars,g & ~LAST),available(cars,g | LAST)))
    phase = first = finish = 0
    for (job,t),need in zip(steps,(13,32,21)):
        if job!=need:
            phase = -1
            break
        phase += 1
        if phase==1:
            first = t
        if phase==3:
            finish = t
    yes = [available(x,union(edges)) for x,edges in states]
    marks = [edges.count(LAST) for x,edges in states]
    pivotal = yes[1] and not available(states[1][0],union(states[1][1]) & ~LAST)
    graft = all(available(states[i][0],union(states[i][1]) | LAST) for i in (0,4))
    cut = yes[6] if phase==3 else -1
    conditions = (phase==3,finish>len(word)-L and marks[1]==1 and not marks[0]+marks[4],
                  yes[1] and not yes[0]+yes[4],pivotal and graft and not cut,
                  not sum(yes[2:4]+marks[2:4]))
    level = next((i for i,valid in enumerate(conditions) if not valid),5)
    def code(bits):
        return sum(2**i for i,v in enumerate(bits[:5]) if v)
    return (phase,first,finish,level,code(yes),code(marks),cut,int(pivotal),on,
            loss,gain,other_loss,other_gain),entries


def samples():
    counts = []
    for name in ('first_examples','later_examples','round_examples'):
        n = 0
        for z in read(name):
            n += 1
            L,b,w = int(z['L']),parse(z['b']),numbers(z['word'])
            assert (len(b),len(w))==(int(z['K']),int(z['H']))
            if name=='round_examples':
                when,orbit,cost,raw,stats = compare(L,b,w)
                bill = cost[2:] if cost else (0,)*4
                output = (*when,stats[6],stats[4],stats[5],*orbit,*bill)
            else:
                output = detail(b,L,w)[0]
            assert output==tuple(map(int,list(z.values())[6:])),(name,z,output)
        counts.append(n)
    return counts


CASES = (
    ('shortest',(),3,'20 12 30 13 20 32 21',5),
    ('continuous',(),4,'13 20 30 30 13 02 32 20 21',5),
    ('cost',(),4,'02 23 12 30 13 32 03 20 21',5),
    ('all_sites',(0,),5,'20 02 12 13 30',0),
    ('bypass',(),5,'13 13 30 32 21',2),
    ('temporary',(),3,'20 12 30 13 32 20 21 13',5))


def exhibits():
    ledger = []
    for name,b,L,text,required in CASES:
        w = numbers(text)
        d,block = detail(b,L,w,name)
        assert d[3]==required
        if name=='all_sites':
            assert d[4]==15
        elif name=='bypass':
            assert d[4]==31 and not d[7]
        else:
            delay,cycle,price,raw,stats = compare(L,b,w)
            if name=='temporary':
                assert delay[0]==2 and cycle[2]==0
            else:
                assert price and not price[4] and cycle[1]==1
                if name=='continuous':
                    assert stats[5]
                elif name=='cost':
                    assert d[9:]==(4,3,15,9) and price[2:4]==(4,3)
                else:
                    assert d[1:3]==(4,7) and d[4:9]==(2,2,0,1,0)
                    assert block[-6][6:8]==('1 1 0 0','02 12 23')
        ledger.extend(block)
    header = 'case,L,day,job,arm,ran,stock,tracks,connected,service,hide12,add12'
    data = [header]+[','.join(map(str,r)) for r in ledger]
    return {'diary.csv':'\n'.join(data)+'\n','route.svg':drawing(ledger)}


def drawing(ledger):
    rows = {(r[4],r[2]):r for r in ledger if r[0]=='shortest'}
    ink,muted,teal,copper = '#173349','#4B6171','#006958','#98431E'
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="800" '
             'viewBox="0 0 1200 800" role="img">',
             '<title>七张重载单如何重新压出路段 12</title>',
             '<desc>实通时多走 13、32、21。第六晚能绕过 12，第七晚必须靠 12。</desc>',
             '<g font-family="PingFang SC, Microsoft YaHei, sans-serif">']
    add = parts.append

    def rect(x,y,w,h,fill,r=0):
        add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')

    def label(x,y,t,sz=20,color=ink,bold=0,align='start'):
        weight = 650 if bold else 400
        add(f'<text x="{x}" y="{y}" text-anchor="{align}" fill="{color}" '
            f'font-size="{sz}" font-weight="{weight}">{t}</text>')

    rect(0,0,1200,800,'#FAF9F4')
    label(45,55,'同样七张单，第七晚谁还能从 0 到 1？',36,ink,1)
    label(46,94,'两辆车，车辙只留三天。第 0 晚车辙相同，改变一辆空车的去向。',22,muted)
    rect(43,120,1114,2,'#D4DBDB')
    label(47,154,'重载日',19,muted)
    label(47,189,'当天订单',22,ink,1)
    names = [('live','实通，车到 1'),('dock','到 1 后封存'),('blocked','未通，车留 0'),
             ('wrong2','错放在 2'),('wrong3','错放在 3')]
    for a,(_,key) in enumerate(names):
        label(47,236+a*43,key,21,teal if a==0 else ink,int(a==0))
    for t in range(1,8):
        x = 293+132*(t-1)
        label(x,154,f'第 {t} 天',18,muted,0,'middle')
        u,v = rows['live',t][3]
        label(x,189,f'{u} → {v}',23,ink,1,'middle')
        for a,(key,_) in enumerate(names):
            row = rows[key,t]
            y = 211+a*43
            if not row[5]:
                c,bg,txt = muted,'#EDF0EF','无车'
            elif not rows['dock',t][5]:
                c,bg,txt = 'white',teal if not a else copper,'走'
            else:
                c,bg,txt = ink,'#D8E5EA','走'
            rect(x-62,y,124,36,bg,5)
            label(x,y+25,txt,19,c,1,'middle')
    label(47,466,'绿色三单让车绕回。棕色两单仅在错放时出车，把错放的车提前运去 0。',21,muted)
    rect(43,491,1114,2,'#D4DBDB')
    cards = [('live',6,'还能借 3 绕路','没有 12，沿 0—2—3—1 通行'),
             ('live',7,'只有 12 接得上','13 到期，刚压出的 12 补上缺口'),
             ('blocked',7,'车在，路断了','两车都在 0，只剩一段 02')]
    for a,(key,t,head,foot) in enumerate(cards):
        x = 43+377*a
        row = rows[key,t]
        prefix = '实通' if key=='live' else '未通'
        y = 514
        color = teal if row[9] else copper
        rect(x,y,360,255,'#E8F2EE' if row[9] else '#F6EAE0',12)
        label(x+180,y+39,f'{prefix}第{t}晚  ·  {head}',22,color,1,'middle')
        loc = [(58,151),(302,151),(180,151),(241,81)]
        for edge in row[7].split():
            i,j = map(int,edge)
            u,v = loc[i]
            w,z = loc[j]
            c = teal if edge=='12' else ink
            width = 9 if edge=='12' else 5
            add(f'<line x1="{x+u}" y1="{y+v}" x2="{x+w}" y2="{y+z}" '
                f'stroke="{c}" stroke-width="{width}"/>')
        for i,(u,v) in enumerate(loc):
            add(f'<circle cx="{x+u}" cy="{y+v}" r="21" stroke="{ink}" '
                'stroke-width="2" fill="white"/>')
            label(x+u,y+v+8,i,23,ink,1,'middle')
        label(x+180,y+224,foot,19,ink,0,'middle')
    parts.extend(['</g>','</svg>'])
    return '\n'.join(parts)+'\n'
