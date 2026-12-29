"""Static illustrations from the public trajectories."""
from html import escape
from math import hypot
from collections import Counter
from bed import read,roots,unpack,pack,live,at,BETA
INK, GRAY, RULE = '#132f40', '#435e6e', '#bdcbd3'
BLUE, GOLD = '#006e78', '#a14309'
SEA, SUN, CLOUD = '#dcf4f0', '#ffead5', '#f1f5f7'


class Panel:
    def __init__(self, width, height, title, desc):
        self.raw = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
                    f'width="{width}" height="{height}" role="img">',
                    f'<title>{escape(title)}</title><desc>{escape(desc)}</desc>',
                    '<g font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif" '
                    'text-anchor="middle">']
        self.rect(0, 0, width, height, 'white', 0)

    def rect(self, x, y, w, h, color, r=9):
        self.raw.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{color}"/>')

    def label(self, x, y, text, size=20, color=INK, weight=500, align='middle'):
        self.raw.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{align}" '
                        f'font-weight="{weight}" fill="{color}">{escape(str(text))}</text>')

    def line(self, x1, y1, x2, y2, color=RULE, width=2):
        self.raw.append(f'<path d="M{x1},{y1} L{x2},{y2}" stroke="{color}" '
                        f'stroke-width="{width}" stroke-linecap="round" fill="none"/>')

    def arrow(self, p, q, color):
        a, b = p
        c, d = q
        length = hypot(c-a, d-b)
        x, y = (c-a)/length, (d-b)/length
        u, v = c-28*x, d-28*y
        points = [(u,v), (u-17*x-10*y,v-17*y+10*x), (u-17*x+10*y,v-17*y-10*x)]
        pts = ' '.join(f'{j:.2f},{k:.2f}' for j,k in points)
        self.raw.append(f'<polygon fill="{color}" points="{pts}"/>')

    def svg(self):
        return '\n'.join(self.raw+['</g>', '</svg>', ''])


def heading(width,height,tag,title,note):
    p = Panel(width,height,title,note)
    p.rect(36,29,8,76,BLUE,3)
    p.label(62,48,tag,18,BLUE,650,'start')
    p.label(60,93,title,32,INK,700,'start')
    p.label(37,138,note,19,GRAY,450,'start')
    return p


def issue(p,x,y,t,color=INK):
    p.label(x,y,t,22,color,650,'start')


def read_one(name,**keys):
    return next(e for e in read(name+'.tsv') if all(e[k]==v for k,v in keys.items()))


def daily():
    p = heading(1100,670,'同日对照   /   装置 A','同一天再漏送，哪边一直通？',
                '日 0 只有经历组失约。下方每格都是从原日历另取的一次共同失约，格内为当天日期。')
    days = [r for r in read('days.tsv') if r['trial']=='A' and int(r['day'])>=4]
    counts = Counter(r['diff'] for r in days)
    colors = {'+':(BLUE,'white'),'-':(GOLD,'white'),'=':(CLOUD,GRAY)}
    for i,r in enumerate(days):
        row,j = divmod(i,22)
        x,y = 37+j*47,175+row*52
        bg,fg = colors[r['diff']]
        p.rect(x,y,42,43,bg,7)
        p.label(x+21,y+29,r['day'],20,fg,650)
    for x,k,msg in [(37,'+','经历组一直通，对照组先断'),(412,'=','两边一直通'),
                    (710,'-','对照组一直通，经历组后断')]:
        p.rect(x,296,24,24,colors[k][0],5)
        p.label(x+34,315,f'{counts[k]} 次   {msg}',18,INK,500,'start')
    p.line(37,353,1063,353)
    issue(p,37,393,'把输的那两天再看久一点')
    p.label(1062,393,'空心格为相通   /   橙色格为中断',17,GRAY,500,'end')
    o = next(roots())
    p.label(37,438,'失约后第几晨',17,GRAY,500,'start')
    for j in range(15):
        p.label(285+j*54,438,j+1,17,GRAY,500)
    for i,(r,arm,name) in enumerate([(days[0],'U','日 4 · 对照组'),(days[13],'W','日 17 · 经历组'),
                                      (days[35],'W','日 39 · 经历组')]):
        y = 459+i*48
        t = getattr(o,arm)
        h = at(t,int(r['day'])-1)
        tr = o.bed.roll(o.bed.day(h,True))
        p.label(37,y+25,name,20,INK,600,'start')
        for j in range(15):
            x = 265+j*54
            if live(at(tr,j)):
                p.rect(x,y,40,34,RULE,6)
                p.rect(x+2,y+2,36,30,'white',5)
            else:
                p.rect(x,y,40,34,GOLD,6)
                p.line(x+12,y+17,x+28,y+17,'white',3)
    p.rect(37,607,1026,45,SUN)
    p.label(53,637,'日 17 和日 39 落在同一相位。第 6 晨才断，此后每隔三晨再断一次。',20,GOLD,600,'start')
    return p.svg()


def words():
    p = heading(1100,640,'连续失约   /   装置 A','同一张供水表，22 个起点都能救回，另 4 个一个也救不回',
                '把两组各自的全部循环相位一同推进。数字表示当前还剩几种不同库存，重合的起点仍一起计入结局。')
    rows = [e for e in read('exhibits.tsv') if e['trial']=='A' and e['schedule']=='for']
    word = rows[0]['word']
    start = 262
    p.label(39,199,'当天乙有没有来',18,GRAY,550,'start')
    for j,key in enumerate('x'+word):
        x = start+69*j
        bg,fg = (CLOUD,GRAY) if j==0 else (SUN,GOLD) if key=='0' else (SEA,BLUE)
        p.rect(x-29,168,58,43,bg,6)
        p.label(x,196,'起点' if not j else '缺' if key=='0' else '来',18,fg,650)
    for k,(arm,color,name) in enumerate([('W',BLUE,'经历组  W'),('U',GOLD,'对照组  U')]):
        y = 271+79*k
        paths = [r['inputs'].split(',') for r in rows if r['arm']==arm]
        p.label(41,y+8,name,21,color,650,'start')
        for j,values in enumerate(zip(*paths,strict=True)):
            x = start+69*j
            if j:
                p.line(x-44,y,x-26,y,RULE,2)
            p.rect(x-24,y-24,48,48,color,12)
            p.label(x,y+8,len(set(values)),22,'white',650)
    p.line(37,404,1062,404)
    for arm,color,bg,name,x in [('W',BLUE,SEA,'经历组',37),('U',GOLD,SUN,'对照组',562)]:
        selected = [r for r in rows if r['arm']==arm]
        n = sum(int(r['stable']) for r in selected)
        p.rect(x,425,501,129,bg,12)
        p.label(x+21,460,f'{name}    {n} / {len(selected)}   最终稳住',24,color,700,'start')
        lines = (['e 干了，a 与 c 各剩两层，乙只能走 ac。','末次失约后第 3 晨起，左右永久相通。'] if arm=='W'
                 else ['只剩 b 和 e 有料，乙先走 e。','此后照常来水，左右仍一直断开。'])
        for j,s in enumerate(lines):
            p.label(x+21,498+29*j,s,19,INK,500,'start')
    p.label(38,592,'这张 11 天的表是搜索后选出的最短见证。经历组全都断过。',19,GRAY,500,'start')
    p.label(38,621,'换成「缺 来 来 缺 缺 来 来 来 缺 缺」，装置 A 恰好反过来，只有对照组能稳住。',19,GRAY,500,'start')
    return p.svg()


def diagram(p,x,y,stock,action):
    # Water and notional service share these vertices. The contact line is separate.
    top,left,right,bottom = (x,y-73),(x-72,y),(x+72,y),(x,y+73)
    pairs = [(top,left),(top,right),(left,bottom),(right,bottom),(left,right)]
    h = unpack(stock)
    for index,(u,v) in enumerate(pairs+[(top,bottom)]):
        wet = bool(h[index])
        use = index in BETA.get(action,())
        fg = GOLD if use else BLUE if wet else '#bfcbd2'
        thick = 8 if use else 5 if wet else 2
        dash = '' if wet else ' stroke-dasharray="5 6"'
        path = (f'M{x},{y-73} C{x+151},{y-106} {x+151},{y+106} {x},{y+73}' if index==5 else
                f'M{u[0]},{u[1]} L{v[0]},{v[1]}')
        p.raw.append(f'<path d="{path}" stroke="{fg}" stroke-width="{thick}" fill="none"{dash}/>')
        mx,my = [(-51,-43),(51,-43),(-51,53),(51,53),(0,-9),(99,7)][index]
        p.label(x+mx,y+my,'abcdxe'[index],17,fg if wet else GRAY,650)
    for (u,v),label in zip((top,left,right,bottom),'上左右下'):
        p.raw.append(f'<circle cx="{u}" cy="{v}" r="14" fill="{INK}"/>')
        p.label(u,v+5,label,14,'white',650)


def example():
    p = heading(1100,782,'一次绕行   /   第 2,865 条','水只绕行一次，原先的旧路就能维持两端',
                '水从上到下。要保的是左与右。橙线为当天送水路线，青线为其他湿管，虚线为干管。')
    e = read_one('opening',id='2865')
    row = list(read('lineage.tsv'))[2864]
    f = read_one('closing',id='2865')
    stocks = (row['before'],e['before'],e['next'],f['orbit'])
    for i,(key,action,name,result) in enumerate(zip(stocks,['-',e['used'],e['go'],'L'],
            ['日 0   乙缺席','日 1   首走 bd','日 2   回到 ac','日 3   稳定循环'],
            ['左右通','左右断','绕过横管再通','横管也通了'])):
        x = 37+i*258
        p.rect(x,166,249,323,CLOUD)
        p.label(x+124,202,name,20,INK,650)
        diagram(p,x+110,315,key,action)
        p.label(x+124,439,result,19,BLUE if i!=1 else GOLD,650)
        p.label(x+124,470,key,19,GRAY,500)
    p.label(37,523,'库存串从左至右为 a、b、c、d、x、e。每单位为三分之一层，满槽为 6。',17,GRAY,500,'start')
    issue(p,37,568,'只把日 2 的一层从 b 挪给 e')
    p.label(1062,568,'人为改位，保持总量、湿槽与下一次选路相同',17,GRAY,500,'end')
    pair = read_one('placed',id='2865',placed='333606')
    for i,(s,title,bg,fg,step,verdict) in enumerate([
        (e['next'],'实际',SEA,BLUE,f['orbit'],'以后只要不连缺，始终通'),
        (pair['placed'],'改位',SUN,GOLD,'646663','回到旧圈，原来的弱点还在')]):
        y = 590+i*69
        p.rect(37,y,1026,59,bg)
        p.label(65,y+38,title,20,fg,700,'start')
        for j,d in enumerate(s):
            p.label(160+25*j,y+38,d,22,fg if j in (1,5) else INK,750 if j in (1,5) else 500)
        p.label(401,y+38,'都走 ac   →',20,INK,500)
        p.label(560,y+38,step,22,INK,650)
        p.label(677,y+38,verdict,21,fg,650,'start')
    p.label(37,761,'两种摆法在正常供水下都能永久相通。日 2 刚接通时若马上再漏一次，实际库存也扛不住。',18,GRAY,500,'start')
    return p.svg()


def ranges():
    p = heading(1100,624,'条件分母   /   只统计首次真断后稳住的历史','扛得住一次，不代表隔再久都能扛住下一次',
                '每个清晨都要过关。反复不断要求存在一个间隔下限，超过或达到它，任意有限次数的失约都能一直通。')
    labels = ['全部获救历史','每个相位都能扛一次','可反复扛住','只用一次新路就够']
    for j,(name,msg) in enumerate([('all','全部历史'),('joint','首次须另走新路且需保留路外物料')]):
        r = read_one('strata',sample=name,basis='id')
        bg,color = (CLOUD,INK) if j==0 else (SEA,BLUE)
        x = 37+j*522
        p.rect(x,169,504,367,bg)
        p.label(x+24,213,msg,22,color,700,'start')
        if j:
            labels[0] = '满足这两项的历史'
        numbers = list(map(int,(r['histories'],r['hold'],r['protect'])))
        if j:
            numbers.append(int(read_one('retired',basis='id')['never_again']))
        for i,(label,c) in enumerate(zip(labels,numbers)):
            y = 265+56*i
            p.label(x+24,y,label,20,INK,500,'start')
            p.label(x+474,y,f'{c:,}',27,color,700,'end')
            if i<len(numbers)-1:
                p.line(x+24,y+15,x+474,y+15,RULE,1)
        p.label(x+24,498,('156 条在反复失约时失去保证' if not j else '8 条对应 4 个不同装置与事故晨组合'),
                19,GOLD if not j else BLUE,600,'start')
    p.label(37,574,'右侧 718 条已经包含在左侧。最初五条又包含在这 718 条里，五条都没有通过单次全相位不断。',18,GRAY,500,'start')
    p.label(37,605,'每个相位只是同一循环的一天。这里没有把不同天数当成独立起源，也没有假设天气概率。',18,GRAY,500,'start')
    return p.svg()


def tables():
    return {'daily.svg':daily(),'words.svg':words(),'once.svg':example(),'scope.svg':ranges()}
