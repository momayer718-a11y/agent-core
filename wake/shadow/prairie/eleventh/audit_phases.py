"""Verify all program phases together via masks on dial configurations."""
from csv import DictReader

from audit_graphs import Board, line, need, shape
from audit_words import Difference, diff


class Phases:
    def __init__(self,n):
        self.board = b = Board(n)
        self.n = n
        self.parents = [[] for _ in b.states]
        for i,row in enumerate(b.actions):
            for x,(_,both,hold,_) in enumerate(row):
                if both==i:
                    continue
                if x:
                    self.parents[both].append((i,2))
                else:
                    self.parents[hold].append((i,0))
                    self.parents[both].append((i,1))
        if n>=3:
            self.model = Difference(n)
            self.groups = []
            for state in b.states:
                j = self.model.index[diff(n,shape(n,state))]
                self.groups.append(int(state[0])*self.model.size+j)

    def close(self,w,sets):
        # Parent transactions of ordinary requests preserve the phase.
        # An error of the special request consumes the current instruction.
        back = [0,0,0]
        flags = [int(w[::-1].translate(str.maketrans('01','10')),2),int(w[::-1],2)]
        todo = [i for i,v in enumerate(sets) if v]
        pending = bytearray(bool(v) for v in sets)
        for t in todo:
            pending[t] = 0
            b = sets[t]
            prev = (b>>1) | ((b&1)<<(len(w)-1))
            back[0],back[1],back[2] = prev&flags[0],prev&flags[1],b
            for i,k in self.parents[t]:
                extension = back[k] | sets[i]
                if extension!=sets[i]:
                    sets[i] = extension
                    if not pending[i]:
                        todo.append(i)
                        pending[i] = 1
        return sets

    def prediction(self,w):
        if '0' not in w:
            mask = (1<<len(w))-1
            return [mask if b else 0 for b in self.board.pure]
        masks = []
        for y in range(self.n):
            all_starts = [self.model.backward(w[p:]+w[:p],y) for p in range(len(w))]
            for j in range(self.model.size):
                masks.append(sum((1<<p) for p,bits in enumerate(all_starts) if bits>>j & 1))
        return [masks[idx] for idx in self.groups]

    def count(self,w):
        mask = (1<<len(w))-1
        seeds = [0]*self.board.size
        for i in self.board.solved:
            seeds[i] = mask
        winning = self.close(w,seeds)
        risky = self.close(w,[mask^b for b in winning])
        if self.n>=3:
            predicted = self.prediction(w)
            need(predicted==winning and all((a^b)==mask for a,b in zip(predicted,risky)),
                 ('full-state disagreement',self.n,w))
        total = self.board.size*len(w)
        return total,sum(map(int.bit_count,winning)),total-sum(map(int.bit_count,risky))


def verify(data):
    rows = []
    count = 0
    for n in (2,3,4):
        graph = Phases(n)
        words = {format(k,'b')[1:] for k in range(2,32)}
        if n>=3:
            wins = [r for r in DictReader(data['periods']) if int(r['n'])==n and int(r['full'])]
            words.add(min(wins,key=lambda r:int(r['length']))['first_best'])
            words.update(r['word'] for r in DictReader(data['programs']) if int(r['n'])==n)
        for w in sorted(words,key=lambda w:(len(w),w)):
            info = graph.count(w)
            count += info[0]
            rows.append(line(n,len(w),w,*info))
        print('Simultaneous phase verification:',n,len(words),'programs',flush=True)
    need(rows==data['direct'][1:] and count==12345738,'augmented graphs')
    print(len(rows),'graphs and',count,'dial and phase states agree.',flush=True)
