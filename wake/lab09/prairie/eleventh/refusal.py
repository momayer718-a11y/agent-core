"""Compare fixed protocols, exact counters, and an intentionally shortened control."""
from functools import lru_cache
from itertools import product
import csv
import sys


def allocations(d):
    for z in product(range(d+1),repeat=3):
        if 0<sum(z)<3*d:
            yield z


def transfer(q,d,i):
    if not q[i] or q[i-1]==d:
        return False
    q[i] -= 1
    q[i-1] += 1
    return True


class Trial:
    def __init__(self,q,d,trace=False):
        self.d = d
        self.bins = list(q)
        self.commands = self.no = 0
        self.record = [] if trace else None

    def ask(self,i):
        self.commands += 1
        if self.commands>12*self.d+12:
            raise TimeoutError
        allowed = transfer(self.bins,self.d,i)
        self.no += not allowed
        if self.record is not None:
            self.record.append(str(i)+('+' if allowed else '-'))
        return allowed

    def empty(self,i):
        count = 0
        while self.ask(i):
            count += 1
        return count

    def test(self):
        while True:
            for i in (0,1,0):
                if not self.ask(i):
                    return int(i==0)

    def sized(self,beta):
        # The integer parameters are used by the size-aware version only.
        h = self.d//2
        if beta<=h:
            for i in range(h+1):
                if not self.ask(0):
                    return int(i!=0)
                if not self.ask(1):
                    return 0
            return 1
        needed = 3*h+2-beta
        if beta<self.d:
            if not self.ask(0):
                return 0
            if not self.ask(2):
                return 1
            needed -= 1
        for _ in range(needed):
            if not self.ask(0):
                return 0
        return 1


def clearing(d):
    # During the group request q[1]+2*q[2] decreases at every success.
    @lru_cache(None)
    def paths(q):
        nexts = []
        for i in (1,2):
            z = list(q)
            if transfer(z,d,i):
                nexts.append(paths(tuple(z)))
        if not nexts:
            return q,0
        assert len(set(nexts))==1
        last,t = nexts[0]
        return last,t+1
    return paths


def run(q,d,program,drain=None,trace=False):
    t = Trial(q,d,trace)
    if program=='group':
        end,steps = drain(q)
        t.bins = list(end)
        t.commands = steps+1
        t.no = 1
    else:
        t.empty(1)
        b = t.empty(2)
        if program=='sized':
            return t.sized(b),t
        if program=='serial':
            t.empty(1)
    return t.test(),t


def tables():
    data = [['d','n','program','allocations','wrong_low','wrong_high','cap_hits',
             'max_commands','max_success','max_refusals','slow_start','first_error','error_trace']]
    for d in range(1,32,2):
        drain = clearing(d)
        for op in ('group','serial','short','sized'):
            states = cuts = slow = no = successes = 0
            wrong = [0,0]
            first = path = example = '-'
            for q in allocations(d):
                states += 1
                try:
                    guess,t = run(q,d,op,drain)
                except TimeoutError:
                    cuts += 1
                    continue
                truth = int(sum(q)*2>3*d)
                if guess!=truth:
                    wrong[truth] += 1
                    if first=='-':
                        first = ' '.join(map(str,q))
                        _,target = run(q,d,op,drain,True)
                        path = ' '.join(target.record)
                if t.commands>slow:
                    slow,example = t.commands,' '.join(map(str,q))
                no = max(no,t.no)
                successes = max(successes,t.commands-t.no)
            data.append([d,3*d,op,states,*wrong,cuts,slow,successes,no,example,first,path])
        drain.cache_clear()
    return [data]


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(tables()[0])
