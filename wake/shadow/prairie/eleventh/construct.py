"""Constructive proofs only. This schedule designer sees the whole synthetic state.

The dials themselves have no access to this designer. Every produced request
and every hold is checked again against the original local transition rules.
"""
from collections import Counter


def demand(test,reason):
    if not test:
        raise ValueError(reason)


class Route:
    def __init__(self,state,program='',phase=0):
        self.n = n = len(state)//2
        self.s = list(map(int,state[:n]))
        self.r = list(map(int,state[n:]))
        self.program = program
        self.phase = phase
        self.events = []
        self.all = tuple(range(n))
        self.others = self.all[1:]

    def solved(self):
        return all(self.r[j]==i for i,j in enumerate(self.s))

    def shape(self):
        n = self.n
        b = []
        old = 0
        for i in self.all:
            old += self.s.count(i)-1
            b.append((self.r[i]+old)%n)
        return b

    def move(self,x,skip=''):
        y = self.s[x]
        demand(self.r[y]!=x,'attempted a successful transaction')
        if self.program and x==0:
            demand(not skip,'two controllers')
            instruction = self.program[self.phase]
            self.phase = (self.phase+1)%len(self.program)
            skip = 'S' if instruction=='0' else ''
        if skip!='S':
            self.s[x] = (y+1)%self.n
        if skip!='R':
            self.r[y] = (self.r[y]+1)%self.n
        self.events.append((x,skip))

    def transfer(self,tokens,skip_last=False):
        if not tokens:
            return
        order = list(tokens)
        y = self.s[order[0]]
        demand(all(self.s[t]==y for t in order),'pieces not together')
        # A possible receiver hold is last and cannot affect earlier choices.
        forbidden = [(self.r[y]+k)%self.n for k in range(len(order))]
        for k,x in enumerate(order):
            if x==forbidden[k]:
                demand(len(order)>1,'last departure blocked')
                j = (k+1)%len(order)
                order[j],order[k] = order[k],order[j]
        for i,x in enumerate(order):
            self.move(x,'R' if skip_last and i+1==len(order) else '')

    def gather(self,pieces):
        # When all ordinary pieces are separate, first try a move that
        # joins a pair. If none exists, use the only available ordinary
        # error, or the controlled piece if all ordinary answers are right.
        seen = set()
        while True:
            counts = Counter(self.s[x] for x in pieces)
            place = next((y for y,c in counts.items() if c>=2),None)
            if place is not None:
                break
            if self.solved():
                return False
            key = tuple(self.s),tuple(self.r),self.phase
            demand(key not in seen,'no-pair cycle')
            seen.add(key)
            choices = [x for x in pieces if self.r[self.s[x]]!=x]
            self.move(next((x for x in choices if (self.s[x]+1)%self.n in counts),
                           choices[0] if choices else 0))
        while True:
            current = [x for x in pieces if self.s[x]==place]
            if len(current)==len(pieces):
                return True
            self.transfer(current)
            place = (place+1)%self.n

    def divide(self,pieces,q,z,final,hold_station=None):
        n = self.n
        first = (z+2)%n
        while self.s[pieces[0]]!=first:
            self.transfer(pieces)
        left = list(pieces)
        plan = []
        expected = self.r.copy()
        for d in range(n):
            y = (first+d)%n
            if q[y] in pieces:
                left.remove(q[y])
            plan.append((y,left.copy()))
            expected[y] = (expected[y]+len(left)-int(y==hold_station))%n
        if len(pieces)==n-1:
            shift = (expected[0]-final[0])%n
            for _ in range(shift*n):
                self.transfer(pieces)
            expected = [(v-shift)%n for v in expected]
        demand(expected==final,'cannot align displays')
        for y,leaving in plan:
            self.transfer(leaving,y==hold_station)
        demand(self.r==final and all(q[self.s[x]]==x for x in self.all),'distribution failed')

    def ordinary(self):
        if self.solved():
            return True
        if not self.gather(self.all):
            return True
        n = self.n
        b = self.shape()
        z = next((i for i in self.all if (b[(i+1)%n]-b[i])%n!=n-1),None)
        if len(set(b))!=n or z is None:
            return False
        q = [(v+z+2)%n for v in b]
        self.divide(self.all,q,z,q)
        return True

    def coin(self,bank,selected):
        n = self.n
        demand(n>=3 and selected and not self.program,'coin preconditions')
        if not self.gather(self.all):
            return True
        chosen = min(selected)
        if bank=='S':
            b = list(self.all)
            z = 0
        else:
            b = self.shape()
            fixed = [b[i] for i in self.all if i not in selected]
            if len(set(fixed))<len(fixed):
                return False
            unused = [i for i in self.all if i not in fixed]
            for i in sorted(selected):
                b[i] = unused.pop()
            z = chosen
        q = [(v+z+2)%n for v in b]
        prepared = [(v+i+1)%n for i,v in enumerate(b)]
        if bank=='R':
            prepared[z] = q[z]
        for _ in range(n*(n-1)):
            y = self.s[0]
            if self.r[y]==prepared[y]:
                self.transfer(self.all)
            elif bank=='S':
                left = list(self.all)
                if self.r[y]==chosen:
                    first = (chosen+1)%n
                    self.move(first)
                    left.remove(first)
                self.move(chosen,'S')
                self.transfer(left)
            else:
                demand(y in selected,'nonselected receiver')
                self.transfer(self.all,True)
        demand(self.r==prepared,'preparation failed')
        self.divide(self.all,q,z,q,z if bank=='R' else None)
        return True

    def clock(self):
        n = self.n
        demand(n>=3 and '0' in self.program,'clock preconditions')
        if not self.gather(self.others):
            return True
        seen = set()
        while True:
            u = self.s[0]
            b = self.shape()
            q = [(v-b[u])%n for v in b]
            key = u,self.phase,tuple(q)
            if key in seen:
                return False
            seen.add(key)
            if len(set(q))==n:
                for d in range(1,n-1):
                    z = (u+d)%n
                    if (q[(z+1)%n]-q[z])%n!=n-1:
                        self.divide(self.others,q,z,q)
                        return True
            if self.program[self.phase]=='0':
                b[u] += 1
                q = [(v-b[u])%n for v in b]
                if all(q[i]==(u-i)%n for i in self.all):
                    pre = q.copy()
                    pre[u] = n-1
                    self.divide(self.others,q,u,pre)
                    self.move(0)
                    return True
            if self.r[u]==0:
                for _ in range(n):
                    self.transfer(self.others)
            self.move(0)


def replay(state,events,bank='',selected=(),program='',phase=0):
    """Independent transaction-level checker. Only the trace supplies decisions."""
    n = len(state)//2
    a = list(map(int,state))
    for x,hold in events:
        y = a[x]
        demand(a[n+y]!=x,'error witness contains a correct answer')
        if program and x==0:
            demand(hold==('S' if program[phase]=='0' else ''),'program step')
            phase = (phase+1)%len(program)
        elif hold:
            demand(bank==hold and (x if bank=='S' else y) in selected,'illegal hold')
        for j,label in ((x,'S'),(n+y,'R')):
            if hold!=label:
                a[j] = (a[j]+1)%n
    demand(all(a[n+a[x]]==x for x in range(n)),'incomplete schedule')
    return ''.join(map(str,a)),phase
