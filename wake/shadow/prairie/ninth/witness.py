"""Construct legal success and failure schedules, without sampling or writing."""
from csv import DictReader
from itertools import product
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
SYMBOLS = 'A+B-'
PAIRS = [''.join(pair) for pair in product(SYMBOLS, repeat=2)]
OFFSETS = [(a,b) for a in range(4) for b in range(a,4)]


def load(name):
    return list(DictReader((ROOT/(name+'.csv')).read_text().splitlines()))


TABLES = {r['rule']:r for r in load('extension')}
PROOFS = json.loads((ROOT/'rewrites.json').read_text())
LOOPS = load('seams')+load('longer')
FIVE = {r['rule']:r for r in load('fair') if r['n']=='5'}


def delta(colors, site, rule):
    y = colors[site]
    a = (colors[site-1]-y) % 4
    b = (colors[(site+1) % len(colors)]-y) % 4
    return int(rule[OFFSETS.index((min(a,b),max(a,b)))])


def tick(colors, site, rule):
    d = delta(colors, site, rule)
    colors[site] = (colors[site]+d) % 4
    return d


class Construction:
    def __init__(self, rule, colors):
        if rule not in TABLES or len(colors)<5 or len(colors)%2==0 or set(colors)-set('0123'):
            raise ValueError('Use a listed rule and an odd word of at least five digits in 0123.')
        spec = TABLES[rule]
        self.case = spec['case']
        self.paths = PROOFS[spec['paths']]
        pairs = spec['normalized_outputs']
        self.moves = dict(zip(PAIRS,[pairs[j:j+2] for j in range(0,32,2)],strict=True))
        self.n = len(colors)
        self.schedule = []
        self.reverse = False
        s = -1 if int(spec['swap_signs']) else 1
        k = 2*int(spec['add_two'])
        self.w = [SYMBOLS[(s*(int(y)-int(x))+k) % 4]
                  for x,y in zip(colors,colors[1:]+colors[:1])]

    def at(self, i):
        return self.w[i % self.n]

    def move(self, i):
        j, k = i % self.n, (i+1) % self.n
        before = self.w[j]+self.w[k]
        after = self.moves[before]
        if before==after:
            raise ValueError('attempted an immobile pair')
        self.schedule.append((-k if self.reverse else k) % self.n)
        self.w[j], self.w[k] = after

    def macro(self, i, key):
        for a, b in zip(self.paths[key], self.paths[key][1:]):
            self.move(i+next(j for j in range(len(a)) if a[j]!=b[j]))

    def done(self):
        return max(self.w.count('+'), self.w.count('-'))==self.n-1

    def positive(self):
        if '-' in self.w:
            if '+' in self.w:
                raise ValueError('mixed signs')
            self.w = list(''.join(self.w[::-1]).translate(str.maketrans('+-','-+')))
            self.reverse = not self.reverse

    def gaps(self, markers):
        ix = [i for i,x in enumerate(self.w) if x in markers]
        for i,j in zip(ix,ix[1:]+ix[:1]):
            yield i, (j-i-1) % self.n

    def remove_opposites(self):
        while '+' in self.w and '-' in self.w:
            i, g = next((i,g) for i,g in self.gaps('+-')
                        if self.w[i]=='+' and self.at(i+g+1)=='-')
            for j in range(g):
                self.move(i+j)
            self.macro(i+g,'+-')
        self.positive()

    def pack(self):
        # Move all pluses to the right end of a linear cut.
        cursor = 0
        for j in range(self.n):
            if self.w[j]!='+':
                for i in range(j-1,cursor-1,-1):
                    self.move(i)
                cursor += 1
        return cursor

    def aligned(self):
        self.remove_opposites()
        while not self.done():
            if 'A' in self.w and 'B' in self.w:
                i, g = next((i,g) for i,g in self.gaps('AB')
                            if self.moves[self.at(i)+self.at(i+g+1)]=='++')
                for j in range(g,0,-1):
                    self.move(i+j)
                self.move(i)
            else:
                self.pack()
                e = self.w[0]
                if 2*e in self.paths:
                    self.macro(0,2*e)
                elif '+' in self.w:
                    self.macro(-1,'+'+2*e)
                else:
                    self.macro(0,4*e)
                    self.remove_opposites()

    def gather(self):
        # Two equal consecutive markers in marker order, with a homogeneous gap.
        i,g = next((i,g) for i,g in self.gaps('AB') if self.at(i)==self.at(i+1+g))
        if g and self.moves[self.at(i)+self.at(i+1)]!=self.at(i)+self.at(i+1):
            for j in range(g):
                self.move(i+j)
            return i+g
        for j in range(g,0,-1):
            self.move(i+j)
        return i

    def double(self):
        for i in range(self.n):
            key = self.at(i)+self.at(i+1)
            if key in ('+-','-+'):
                self.macro(i,key)
                return i
        return self.gather()

    def set_pair(self,i,e):
        if self.at(i)!=e:
            self.macro(i,self.at(i)*2)

    def carry(self, i, count):
        for _ in range(count):
            x = self.at(i+2)
            if x in 'AB':
                self.set_pair(i,x)
            else:
                self.set_pair(i,'B' if x=='+' else 'A')
                self.move(i+1)
                self.move(i)
            i += 1
        return i

    def opposed(self):
        if self.done():
            return
        i = self.double()
        m = self.n-2
        while '+' in self.w and '-' in self.w:
            start,_ = next((j,g) for j,g in self.gaps('+-')
                             if self.at(j)=='+' and self.at(j+g+1)=='-')
            # Place the double immediately before the selected plus.
            i = self.carry(i,(start-i-2) % self.n)
            while self.at(i+3)!='-':
                if self.at(i+3)=='A':
                    self.move(i+2)
                    i = self.carry(i,1)
                else:
                    # BB+B -> B+BB, then move the double around to just before +.
                    self.set_pair(i,'B')
                    self.move(i+1)
                    i = self.carry(i+2,m-1)
            self.macro(i+2,'+-')
        self.positive()
        while not self.done():
            i = self.double()
            j = next(j for j in range(m) if self.at(i+2+j) in 'AB')
            x = self.at(i+2+j)
            y = 'B' if x=='A' else 'A'
            before = self.moves[y+x]=='++'
            i = self.carry(i,j if before else j+1)
            self.set_pair(i,y)
            self.move(i+1 if before else i-1)

    def five(self):
        # Only the five-letter base case uses a finite graph.
        first = ''.join(self.w)
        queue = [first]
        path = {first:()}
        for w in queue:
            if w.count('+')==4:
                for i in path[w]:
                    self.move(i)
                return
            for i in range(5):
                v = list(w)
                v[i],v[(i+1)%5] = self.moves[w[i]+w[(i+1)%5]]
                z = ''.join(v)
                if z not in path:
                    path[z] = path[w]+(i,)
                    queue.append(z)
        raise ValueError('no base case')

    def oneway(self):
        while 'B' in self.w:
            for i in range(self.n):
                key = self.at(i)+self.at(i+1)
                if key in ('+-','-+'):
                    self.macro(i,key)
                    break
            else:
                if self.done():
                    return
                i = self.gather()
                if self.at(i)=='B':
                    self.macro(i,'BB')
                else:
                    while self.at(i+2)!='B':
                        if self.at(i+2)!='A':
                            self.macro(i,'AA'+self.at(i+2))
                        i += 1
                    self.move(i+1)
        self.remove_opposites()
        while not self.done():
            count = self.pack()
            if count==self.n:
                if count==5:
                    self.five()
                else:
                    self.macro(0,'AAAAAA')
            elif count>=5:
                self.macro(count-5,'AAAAA++')
            else:
                self.move(self.n-1)
                for i in range(self.n-2,3,-1):
                    self.move(i)
                self.macro(1,'AA+A+')

    def build(self):
        getattr(self,self.case)()
        if not self.done():
            raise ValueError('incomplete construction')
        return self.schedule


def sweep(rule, initial):
    plan = Construction(rule, initial).build()
    w = list(map(int,initial))
    for i in plan:
        if not tick(w,i,rule):
            raise ValueError('unexpected hold')
    start = ''.join(map(str,w))
    trace = []
    n = len(w)
    for _ in range(n+1):
        [i] = [j for j in range(n) if delta(w,j,rule)]
        tick(w,i,rule)
        trace.append(i)
    steps = {(b-a)%n for a,b in zip(trace,trace[1:])}
    if steps not in ({1},{n-1}):
        raise ValueError('not a directed lap')
    return plan,start,trace


def obstruction(rule,n):
    choices = [r for r in LOOPS if r['rule']==rule and r['fair_loop']=='1'
               and int(r['single_return']) and int(r['n'])<=n and (n-int(r['n']))%4==0]
    reset = next((int(r['single_return']) for r in LOOPS
                  if r['rule']==rule and r['n']=='5' and r['edge']=='0'),0)
    if reset:
        start = '0'*n
        seq = [i for i in range(n) for _ in range(reset)]
    elif choices:
        r = choices[0]
        extra = n-int(r['n'])
        w = r['start']
        start = w[0]+''.join(str(i*int(r['edge'])%4) for i in range(1,extra+1))+w[1:]
        seq = [i+extra if i else 0 for i in map(int,r['schedule'])]
        seq.extend(i for i in range(1,extra+1) for _ in range(int(r['single_return'])))
    elif n==5:
        start = FIVE[rule]['loop_start']
        seq = list(map(int,FIVE[rule]['repeat']))*4
    else:
        raise ValueError('missing obstruction')
    z = list(map(int,start))
    for i in seq:
        tick(z,i,rule)
    if z!=list(map(int,start)) or set(seq)!=set(range(n)):
        raise ValueError('not a closed fair schedule')
    return start,seq


if __name__ == '__main__':
    import sys
    name, initial = sys.argv[1:] if len(sys.argv)>1 else ('2033100211','00000')
    actions,locked,lap = sweep(name,initial)
    print('Rule',name,'initial',initial)
    print('One legal start sequence',*actions)
    print('Locked colors',locked)
    print('Only possible reads',*lap)
    w,loop = obstruction(name,len(initial))
    print('Fair counterexample initial',w)
    print('Repeat these site choices',*loop)
