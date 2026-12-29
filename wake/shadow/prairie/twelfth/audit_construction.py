"""Execute the constructive part of BIT.md on the existing finite-distance witnesses."""
from csv import DictReader

from audit_rules import check, string
from witness import run


class Construction:
    """Offline path designer. Only the local transaction executes during replay."""
    def __init__(self,n,rule,state):
        self.n = n
        self.s = list(map(int,state[:n]))
        self.r = list(map(int,state[n:2*n]))
        self.bit = int(state[-1])
        self.c,self.e,self.a = [list(map(int,rule[j:j+2])) for j in (0,2,4)]
        self.word = []
        self.ordinary = range(1,n)

    def feedback(self,x):
        return self.r[self.s[x]]==x

    def send(self,x,right=False):
        check(self.feedback(x)==right,'unexpected feedback')
        self.word.append(x)
        y,b = self.s[x],self.bit
        if x==0:
            self.bit = (self.c if right else self.e)[b]
        if not right:
            self.r[y] = (self.r[y]+1)%self.n
            if x!=0 or self.a[b]:
                self.s[x] = (y+1)%self.n

    def push(self,group):
        # Send every selected ordinary piece one station forward.
        z = list(group)
        y = self.s[z[0]]
        check(all(x and self.s[x]==y for x in z),'split group')
        for i in range(len(z)):
            if z[i]==(self.r[y]+i)%self.n:
                check(len(z)>1,'blocked singleton')
                j = (i+1)%len(z)
                z[i],z[j] = z[j],z[i]
        for x in z:
            self.send(x)

    def gather(self):
        seen = set()
        while not all(self.feedback(x) for x in range(self.n)):
            tag = (tuple(self.s),tuple(self.r),self.bit)
            check(tag not in seen,'gathering loop')
            seen.add(tag)
            bins = [[x for x in self.ordinary if self.s[x]==y] for y in range(self.n)]
            station = next((i for i,z in enumerate(bins) if len(z)>1),None)
            if station is not None:
                for _ in range(self.n-1):
                    self.push([x for x in self.ordinary if self.s[x]==station])
                    station = (station+1)%self.n
                check(len(set(self.s[1:]))==1,'missing piece')
                return True
            hole = bins.index([])
            wrong = [x for x in self.ordinary if not self.feedback(x)]
            if wrong:
                self.send(min(wrong,key=lambda x:(self.s[x]+1)%self.n==hole))
            else:
                self.send(0)
        return False

    def spin(self):
        prev = self.r.copy()
        for _ in range(self.n):
            self.push(self.ordinary)
        check(self.r==[(v-1)%self.n for v in prev],'one circuit')

    def force(self,right):
        for _ in range(self.n):
            if self.feedback(0)==right:
                self.send(0,right)
                return
            self.spin()
        raise ValueError('unavailable feedback')

    def increments(self):
        # Desired correction up to the overall additive shift of the contour.
        extra = 0
        need = []
        for y in range(self.n):
            extra += self.s.count(y)-1
            need.append((y-self.r[y]-extra)%self.n)
        return need

    def adjust(self):
        need = self.increments()
        if self.c==[1,0]:
            for _ in range(self.n):
                for move in [0]*need[self.s[0]]+[1]:
                    if self.a[self.bit]!=move:
                        self.force(True)
                    self.force(False)
        elif not self.a[self.c[0]]:
            for _ in range(self.n):
                for _ in range(need[self.s[0]] or self.n):
                    self.force(True)
                    self.force(False)
                self.force(False)
        else:
            self.force(True)
            self.force(False)
            for lap in range(self.n-1):
                for _ in range(self.n):
                    if lap<need[self.s[0]]:
                        self.force(False)
                    self.force(True)
                    self.force(False)
        check(len(set(self.increments()))==1,'contour mismatch')

    def construct(self):
        if self.gather():
            self.adjust()
            start = (self.s[0]+1)%self.n
            for _ in range((start-self.s[1])%self.n):
                self.push(self.ordinary)
            # At the first split n-2 departures must leave display 1.
            for _ in range((self.r[start]+self.n-2-1)%self.n):
                self.spin()
            for k in range(1,self.n-1):
                self.push(range(k+1,self.n))
        check(all(self.feedback(x) for x in range(self.n)),'split failed')
        return string(self.word),string(self.s+self.r+[self.bit])


def verify(data):
    selected = {(r['n'],r['cea']) for r in DictReader(data['first'])
                if int(r['n'])>=3 and r['states']==r['almost_sure']}
    count = 0
    for row in DictReader(data['distance']):
        rule = row['cea']
        if (row['n'],rule) not in selected:
            continue
        n = int(row['n'])
        initial = row['first']
        word,final = Construction(n,rule,initial).construct()
        at,end = run(initial,string(range(n)),rule,word)
        check(end==final and at is not None and at>=int(row['steps']),'path replay')
        count += 1
    check(count==1086,'distance witnesses')
    print('Replayed proof constructions for',count,'distance witnesses.',flush=True)
