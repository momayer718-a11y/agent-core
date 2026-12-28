from model import *
import csv

def duration():
    for s in [201,202]:
        for arm in ['long','fresh','reset','one_goal']:
            x=start(s)
            flip=False
            for i in range(8):
                if i%2==0 and arm in ['fresh','reset']:
                    flip=False
                    if arm=='reset':x=start(s)
                t=[10,2,8,4][0 if arm=='one_goal' else i//2]
                if s==202:t=12-t
                a=body(x[0],0,t)
                if flip:a=a.translate(str.maketrans('AB','BA'))
                y=step(x,a,'normal' if i<4 else 'reverse')
                yield (s,arm,i+1,t,x[0],int(flip),a,y[0],abs(t-y[0]))
                change=(y[0]-x[0])*{'A':1,'B':-1,'C':0}[a]
                if change:flip=change<0
                x=y
                if x[-1]==4:break

if __name__=='__main__':
    with open('duration.csv','w') as f:csv.writer(f,lineterminator='\n').writerows(duration())
