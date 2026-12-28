import csv
import json
from random import Random
from run import field, play

def both(x,y):
    return int(x>0 and y>0)

def variants(g):
    l,r,o,*bits = g
    yield 'original',g,None
    yield 'empty',[0]*7,None
    yield 'low',g[:3]+[0]*4,None
    yield 'high',g[:3]+[1]*4,None
    yield 'wrong',[l,l,o]+bits,None
    yield 'X',[0,0,1]+[0]*4,None
    yield 'Y',[0,0,2]+[0]*4,None
    yield 'fixed',g,both

def test():
    with open('freeze.json') as f:
        data = json.load(f)
    assert data['winner']==8
    with open('hold.csv','x') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow('source field variant score5 used open mask'.split())
        for i,line in enumerate(data['lines']):
            first = line[0][0]
            if first['stable'] is None:
                continue
            for seed in range(20100,20164):
                scene = field(Random(seed))
                for name,g,gate in variants(first['g']):
                    w.writerow([10100+i,seed,name,*play(g,scene,hard=gate)])

if __name__=='__main__':
    test()
