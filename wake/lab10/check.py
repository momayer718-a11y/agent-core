from trials import *
from duration import duration
from pathlib import Path
from collections import Counter

root=Path(__file__).resolve().parent
def check(file,expected):
    with (root/file).open() as f:
        assert list(csv.reader(f))==[list(map(str,row)) for row in expected],file

def visit(data):
    assert len(data)==16
    states={}
    for n,row in enumerate(data):
        s,r,g,t,p,a,u,b,v,e,f=[int(z) if z.isdigit() else z for z in row]
        goal=[10,2,8,4][n//4]
        assert (s,r,g,t,e,f)==(201+n%4//2,n%2,n//4+1,goal if n%4<2 else 12-goal,1,1)
        x=start(s) if r or g==1 else states[s]
        assert p==x[0]
        for act,y in [(a,u),(b,v)]:
            x=step(x,act,'reverse' if g>2 else 'normal')
            assert x[0]==y
        if not r:states[s]=x
        if g>2:assert abs(u-t)>abs(p-t) and abs(v-t)<abs(u-t) and a!=b

def run():
    for file,seeds in [('explore',range(11,19)),('hold',range(101,133))]:
        data=[x for s in seeds for x in history(s)]
        check(file+'.csv',data)
        print(file,len(data),sum(x[-1]==4 for x in data),[sum(x[1]>192 and abs(x[4]-6)<=d for x in data) for d in [4,1]])
    check('pairs.csv',pairs())
    assert len(pairs())==31
    allrows={}
    for flag,name in enumerate(['cross','controls']):
        data=list(rows(flag))
        check(name+'.csv',[header,*data])
        allrows.update({tuple(x[:5]):x[5:] for x in data})
    for (s,h,b,m,c),row in allrows.items():
        if m=='normal':assert row==allrows[s,h,b,'sham',c]
        if c=='dial':assert row==allrows[s,h,b,m,'live']
        if c=='other' and m!='reverse':assert row[2]==allrows[s,3-h,b,m,'live'][2]
        if m=='reverse' and c=='other':
            donor=allrows[s,3-h,b,m,'live'][1].split('.')
            assert row[2].split('.')==(['2']+donor+[donor[-1]]*12)[:len(row[0])]
        if m=='reverse' and c=='probe':assert row[0][:2]=='AB' and row[5:7]==[2,2] and row[-1]
    for m in modes:
        for c in arms:
            group=[x for k,x in allrows.items() if k[0] and k[3:]==(m,c)]
            assert len(group)==120
            print(m,c,*[sum(x[i] if i!=7 else bool(x[i]) for x in group) for i in (3,4,7,9)])
        for artificial in [False,True]:
            cells=Counter((h,b) for (s,h,b,mode,c),x in allrows.items() if (s==0)==artificial and mode==m and c=='live' and x[7])
            print('manual' if artificial else 'sample',[cells[h,b] for h in [1,2] for b in [1,2]])
    check('duration.csv',duration())
    with (root/'visits.csv').open() as f:data=list(csv.reader(f))[1:]
    visit(data)
    for col in (5,9,10):
        bad=[x[:] for x in data]
        bad[0][col]='B' if col==5 else '0'
        try:visit(bad)
        except AssertionError:continue
        raise ValueError('accepted mutation')
    for n,row in enumerate(data):
        s,r,g,t,p,a,u,b,v,e,f=row
        actions=[x[6] for x in duration() if x[0]==int(s) and x[1]==('reset' if int(r) else 'fresh') and (x[2]+1)//2==int(g)]
        assert (actions==[a,b])==(n!=7)
    print('OK',len(allrows),'traces, 16 visits, 3 mutations rejected')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    run()
