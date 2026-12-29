"""Two static figures from the exact diary and terminal frequencies."""
from fractions import Fraction as F
from separate import read

NAVY = '#142F40'
MUTED = '#465F6E'
GREEN = '#046752'
RUST = '#9A4018'
BORDER = '#CED8D6'
LIGHT = '#E4F2EB'
SAND = '#F7E9DC'
WHITE = '#FFFFFF'


class Sheet:
    def __init__(self,title,alt,h):
        self.parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" '
                      f'height="{h}" viewBox="0 0 1200 {h}" role="img">',
                      f'<title>{title}</title><desc>{alt}</desc>',
                      '<g font-family="PingFang SC, Microsoft YaHei, sans-serif">']
        self.rect(0,0,1200,h,'#FBFAF6')
        self.label(42,57,title,36,NAVY,True)

    def rect(self,x,y,w,h,fill,r=0):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                          f'fill="{fill}" rx="{r}"/>')

    def label(self,x,y,t,sz=21,color=NAVY,bold=False,pos='start'):
        weight = 650 if bold else 400
        self.parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{sz}" '
                          f'text-anchor="{pos}" font-weight="{weight}">{t}</text>')

    def mid(self,x,y,t,sz=21,color=NAVY,bold=False):
        self.label(x,y,t,sz,color,bold,'middle')

    def rule(self,y):
        self.rect(42,y,1116,2,BORDER)

    def render(self):
        return '\n'.join([*self.parts,'</g>','</svg>'])+'\n'


def notch():
    records = {(int(z['day']),z['device']):z for z in read('wear_diary')
               if z['K']=='6' and z['d']=='7' and z['kind']=='strict'}
    assert len(records)==42 and all(x['drive']=='0' for x in records.values())
    s = Sheet('第十三天还在接错，第十四晚怎样转回来？',
              'A 跟随台轴。第十三天真受影响的货落空。次日两槽都来，'
              '只有弯远端组可以让 A 杆比 B 杆长。',805)
    s.label(43,99,'A 由本台带动，B 跟外钟。第 5 晚配重满 6 件，台上的换拍过 7 天才传到 A。',22,MUTED)
    s.rule(124)
    for i,lbl in enumerate(('天数','当天来货','A 杆位置','B 杆位置','晚间板位')):
        s.label(48,164+i*48,lbl,21,NAVY,i==4)
    for j,day in enumerate(range(5,14)):
        x = 229+j*108
        z = records[day,'far']
        for key in ('A','B','active','caught'):
            assert len({records[day,g][key] for g in ('plain','far','near')})==1
        s.mid(x,164,day,21,GREEN if day==13 else NAVY,True)
        s.rect(x-51,181,102,40,SAND if day==13 else '#EAEFEE',4)
        s.mid(x,209,('空','A','B','A 和 B')[int(z['job'])],20,RUST if day==13 else MUTED)
        for i,slot in enumerate(('A','B')):
            num = int(z[slot])
            s.mid(x,261+48*i,str(num).replace('-','−'),24,NAVY,day==13)
        who = 'AB'[int(z['active'])]
        s.rect(x-51,326,102,40,GREEN if who=='A' else RUST,4)
        s.mid(x,354,who,22,WHITE,True)
    s.label(44,411,'第 8 天 B 撞回，第 11 天 A 撞回。第 13 天 A 首次随台轴换拍，货却落空了。',22,MUTED)
    s.label(44,450,'此前三组的杆长和板位相同。第 14 天，两槽都有货，都先用晨间的板接走了 B。',22,MUTED)
    s.rule(476)
    s.label(44,520,'第 14 晚收工后',25,NAVY,True)
    s.label(260,520,'长的一侧接板，等长保留昨天的位置。',20,MUTED)
    for i,(kind,caption) in enumerate((('plain','不弯'),('far','弯远端'),('near','弯近端'))):
        r = records[14,kind]
        x = 42+i*378
        col = GREEN if r['active']=='0' else RUST
        s.rect(x,546,360,218,LIGHT if col==GREEN else SAND,12)
        s.mid(x+180,585,caption,23,col,True)
        for j,label in enumerate('AB'):
            y = 630+44*j
            s.label(x+26,y,label,21,NAVY,True)
            for k in range(3):
                s.rect(x+68+k*72,y-19,65,20,NAVY if k<abs(int(r[label])) else WHITE,3)
            s.label(x+302,y,r[label].replace('-','−'),22,NAVY,True)
        name = '转到 A' if r['active']=='0' else '留在 B'
        s.mid(x+180,736,name,26,col,True)
    return s.render()


def comparison():
    source = {(int(z['K']),int(z['d'])):z for z in read('mirror') if z['r']=='1'}
    s = Sheet('来货完全相同，谁先满斗会改变接板的去向',
              '外台阈值固定为 9。迟七天时，本台阈值 6、9、12 的正确率分别为 '
              '93.90%、50% 和 2.35%。只有同阈值时上界也只有一半。',789)
    s.label(44,100,'外台阈值固定为 9。条长为接板最终选对本台传动槽的概率，黑线为知道两台换拍日的观察上限。',21,MUTED)
    s.rule(124)
    s.mid(100,171,'本台阈值',20,NAVY,True)
    for x,title in ((198,'立即传到'),(686,'迟 7 天传到')):
        s.label(x,171,title,24,NAVY,True)
        for n,lbl in enumerate(('0','50%','100%')):
            s.mid(x+n*174,206,lbl,17,MUTED)
    for i,k in enumerate(range(6,13)):
        y = 244+i*59
        if k==9:
            s.rect(38,y-26,1124,52,'#E4EAE9',6)
        s.mid(100,y+7,k,23,NAVY,True)
        for j,d in enumerate((0,7)):
            r = source[k,d]
            prob,top = (F(r[q]) for q in ('right','ceiling'))
            col = GREEN if prob>F(1,2) else RUST if prob<F(1,2) else MUTED
            x = 198+j*488
            s.rect(x,y-11,348,22,'#E3E8E6' if k!=9 else WHITE,3)
            s.rect(x,y-11,round(348*float(prob),2),22,col,3)
            s.rect(x+round(348*float(top),2)-2,y-17,4,34,NAVY)
            s.label(x+366,y+7,f'{float(prob):.2%}',20,col,True)
    s.rule(650)
    s.label(45,696,'阈值同为 9，两台总是同晚换拍。把轴对调，真因换了，能看到的记录却完全一样。',21,NAVY,True)
    s.label(45,742,'迟 7 天、阈值为 6 或 12 时，观察上限都是 99.85%。接板实际选对 93.90% 和 2.35%。',21,MUTED)
    return s.render()


def run():
    return {'turn.svg':notch(),'timing.svg':comparison()}
