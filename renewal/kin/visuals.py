"""Recreate two static observation figures, with numbers tied to audited tables."""
import json
import sys

from . import readout as rr, world as w
from .plate import Plate, INK, GRAY, LINE, TEAL, ORANGE, AZURE
from .pulse import world as other
from .surface import require


def comparison():
    data=json.loads((w.HERE/'wide.json').read_text())
    u,v=[[t for t in rows if t['cap']<=3] for k,rows in sorted(data['rows'].items())]
    u.sort(key=lambda q:q['size'])
    v.sort(key=lambda q:q['size'])
    constraint=data['joint']['3']
    require([q['ratio'] for q in u]==['2','2'] and
            [q['ratio'] for q in v]==['2','(3, +∞)','(2, +∞)','3/2'],'wrong caption')
    d=Plate(1240,765,'两条相同找回两个未知数',
            '每口最多三线。第一段试算有两种解释，第二段有四种。线数和比价同时相等只有七条线且直连价比二。')
    d.text(42,55,'不知道是多少，只知道两边相同',36,700)
    d.text(1196,49,'第 3 块地    /    种子 1',18,600,GRAY,'end')
    d.text(42,97,'两位来访者都试过许多接法。抹掉分数，只留哪些口需要相通、哪些结果打平和谁更好。',21,400,GRAY)
    d.text(42,135,'八个口，每口最多三条线。中转算一份。价比表示直连值几份。下表列出全部可能的组合。',19,400,GRAY)
    d.box(42,166,1156,350,'white',14,LINE)
    d.text(65,208,'第一位的解释',19,600,GRAY)
    d.text(283,208,'第二位的四种解释',19,600,GRAY)
    for i,tag in enumerate(['7 条线，价比 2','8 条线，价比 > 3','9 条线，价比 > 2','10 条线，价比 1.5']):
        d.text(388+i*226,259,tag,19,600,INK,'middle')
    for j,l in enumerate(u):
        d.text(66,344+j*104,str(l['size'])+' 条线，价比 2',19,600)
        for i,r in enumerate(v):
            x,y=282+i*226,293+j*104
            match=(l['size']==r['size'],r['two'])
            bg,c,title={
                (True,True):(TEAL,'white','两项都相同'),
                (True,False):('#e4edf7',AZURE,'只有线数相同'),
                (False,True):('#feeee2',ORANGE,'只有价比相同'),
                (False,False):('#f1f3f4',GRAY,'两项都不同')
            }[match]
            d.box(x,y,212,86,bg,9)
            d.text(x+106,y+51,title,19,650,c,'middle')
    labels=['互不约束','只知等量','只知同价','两项都知']
    values=[constraint['none'],constraint['equal_size'],constraint['equal_rate'],len(constraint['both'])]
    require(values==[8,2,2,1] and len(data['joint']['4']['both'])==21,'counts')
    d.text(44,571,'相容的组合数',22,650)
    for j,(txt,value) in enumerate(zip(labels,values)):
        x=390+j*225
        c=TEAL if j==3 else INK
        d.text(x,570,txt,19,550,c,'middle')
        d.text(x,624,str(value),42,700,c,'middle')
    d.box(42,657,1156,76,'#e1eeea',10)
    d.text(67,703,'每口最多三线时，唯一解是两边都用了 7 条线，直连值 2 份。只把上限放宽到四线，就剩 21 种组合。',20,650,TEAL)
    return d.finish()


def before_after():
    q=other.pairing(1)
    left,right=[q['raw'][k] for k in 'AB']
    totals=list(map(sum,left))
    require(all(list(map(sum,h))==totals==list(map(sum,zip(*h))) for h in [left,right]),
            'not identical marginal counts')
    require(q['values']==list(range(2,15,2)) and totals[-1]==144 and sum(totals)==40320 and
            left[-1]==[0,0,0,32,48,64,0] and right[-1]==[0,0,16,0,64,64,0],'example drift')
    score=50+25*sum(abs(x-y) for a,b in zip(left,right) for x,y in zip(a,b))/sum(totals)
    d=Plate(1240,815,'同样的两个时刻，不同的前后对应',
            '两边各穷举四万零三百二十种安装。每个时刻的读数次数完全相同。只追踪原来得十四分的安装，交换后落到六分和八分的次数不同。')
    d.text(42,55,'同一批读数，有两种不同的过去',36,700)
    d.text(1198,50,'配对试验    /    发现例',18,600,GRAY,'end')
    d.text(42,97,'对两张不同的需求图，各做完 40,320 种安装。每次交换第 2 和第 5 号插口上的机器，再读一次分数。',20,400,GRAY)
    d.box(42,126,1156,237,'white',14,LINE)
    d.text(66,165,'单看交换前，或单看交换后，两个世界里每个分数出现的次数都相同。',21,650)
    baseline=297
    for j,(score_value,n) in enumerate(zip(q['values'],totals)):
        x=140+160*j
        high=max(2,85*n/max(totals))
        col=ORANGE if j==6 else TEAL
        d.box(x-44,baseline-high,88,high,col,2)
        d.text(x,baseline-high-12,f'{n:,}',18,600,col,'middle')
        d.text(x,332,f'{score_value} 分',18,550,GRAY,'middle')
    d.text(44,415,'只跟踪交换前得 14 分的 144 次安装',26,700)
    d.text(44,450,'它们后来去了哪里？只画有记录的去向，每个圆点代表 16 次。',19,400,GRAY)
    centers=[415,630,846,1062]
    for j,(x,score_value) in enumerate(zip(centers,q['values'][2:6])):
        d.text(x,501,f'变成 {score_value} 分',19,600,GRAY,'middle')
    for i,(row,name,c) in enumerate([(left,'世界 A',TEAL),(right,'世界 B',AZURE)]):
        y=552+86*i
        d.text(68,y+7,name,23,650,c)
        d.text(205,y+7,'144 次',18,450,GRAY)
        for j,x in enumerate(centers):
            n=row[-1][j+2]
            require(n%16==0,'fractional count')
            if j<2:
                d.box(x-98,y-35,196,70,'#faeee3',8)
            if n:
                for m in range(n//16):
                    d.dot(x-25+(m-(n//16-1)/2)*24,y,9,c)
            d.text(x+54,y+7,str(n),22,700,ORANGE if j<2 else INK,'middle')
    d.line(44,702,1196,702)
    d.text(44,745,'原来得 14 分，此后变成 8 分的只有 A。变成 6 分的只有 B。',22,650,INK)
    d.text(44,783,f'这两个去向都很罕见。两边先验各半，单看任意一对前后读数，最佳辨别率也只有 {score:.2f}%。',19,450,GRAY)
    return d.finish()


if __name__=='__main__':
    rr.write_files({'shared.svg':comparison(),'pulse/steps.svg':before_after()},'--write' in sys.argv)
