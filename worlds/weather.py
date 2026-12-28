"""Stress test: synthetic time shifts, noise and more mouths. No live subjects."""
from collections import Counter, defaultdict
import random

from .replay import Board, feed
from .series import seed


def pair_score(gaps, old, tie_order):
    rank = sorted(tie_order, key=lambda j: 2*old[j]-gaps.gaps[j])
    a,b,c,d = rank[:4]
    e,f,g,h = rank[:-5:-1]
    labels = gaps.colors
    return sum((labels[a]==labels[d], labels[e]==labels[h],
                labels[b]!=labels[f], labels[c]!=labels[g]))


def difference(trace, before, after, order):
    for j in order:
        trace.extend([j]*(after.gaps[j]-before.gaps[j]))


def time_tests(before, first, second, same, order1, order2, ties, rng):
    history = []
    difference(history, before, first, order1)
    split = len(history)
    difference(history, first, second, sorted(order2,key=lambda j:first.gaps[j]!=1))
    out = {'no_age':pair_score(second,second.gaps,ties),
           'same_diet':pair_score(same,first.gaps,ties)}
    for shift in (-12,-8,-4,0,4,8,12):
        old = Counter(history[:max(0,split+shift)])
        out['shift'+str(shift)] = pair_score(second,old,ties)
    noise = [rng.random() for _ in history]
    for p in (.10,.25,.50):
        old = Counter(j for k,j in enumerate(history) if (k<split) != (noise[k]<p))
        out['error'+str(p)] = pair_score(second,old,ties)
    return out


def accuracy(train, test):
    hits = 0
    for (feature,c), n in test.items():
        other = 'B' if c=='A' else 'A'
        margin = train[feature,c]-train[feature,other]
        hits += n if margin>0 else n/2 if margin==0 else 0
    return hits/test.total()


def experiment(n=20000):
    summary = Counter()
    # One feature table per generation, per split. No labels from the test fold in training.
    groups = [defaultdict(Counter),defaultdict(Counter)]
    stock = Counter()
    empty = Counter()
    for i in range(n):
        rng = random.Random(seed(i,'weather'))
        colors = list('AB'*12)
        rng.shuffle(colors)
        bare = Board(''.join(colors),(0,)*24)
        orders = [rng.sample(range(24),24) for _ in range(8)]
        first = feed(bare,'A',20,False,orders[0])[0]
        second = feed(first,'B',12,True,orders[1])[0]
        whole_first = sorted(orders[1],key=lambda j:first.gaps[j]!=0)
        same = feed(first,'A',12,False,whole_first)[0]
        summary.update(time_tests(bare,first,second,same,orders[0],orders[1],
                                  rng.sample(range(24),24),rng))
        table = groups[int(i>=n//2)]
        history = [()]*24
        board = bare
        for k in range(8):
            prev = board
            if k<2:
                board = (first,second)[k]
            else:
                board = feed(prev,'AB'[k%2],12,True,orders[k])[0]
            stock[k] += 96-sum(board.gaps)
            empty[k] += sum(board.gaps)==96
            for j,(g,c) in enumerate(zip(board.gaps,board.colors)):
                old = prev.gaps[j]
                history[j] += (g-old,)
                table[k,0][g,c] += 1
                table[k,1][(old,g-old),c] += 1
                table[k,2][history[j],c] += 1
    print('boards',n,'fixed pair score, maximum 4')
    for key,value in summary.items():
        print(key,value/n)
    print('generation, mean stock, empty fraction, held-out accuracy: total, recent, all')
    for k in range(8):
        print(k+1, stock[k]/n, empty[k]/n,
              *(accuracy(groups[0][k,t],groups[1][k,t]) for t in range(3)))


if __name__ == '__main__':
    experiment()
