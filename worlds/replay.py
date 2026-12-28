"""Policy replays. These are fixed local programs, never counted as live entrants."""
from collections import Counter
from math import prod
from pathlib import Path
import random
from statistics import mean
import sys

from .measure import Board, audit
from .series import seed


def feed(board, want, budget, priority=False, order=range(24)):
    """Only see color on first bite. Always finish a match if budget permits."""
    g = list(board.gaps)
    if priority:
        order = sorted(order, key=lambda j:g[j]!=1)
    points = 0
    for j in order:
        if budget <= 1:
            break
        if g[j] == 4:
            continue
        budget -= 1
        g[j] += 1
        if board.colors[j] != want:
            points -= 2
            continue
        extra = min(budget,4-g[j])
        budget -= extra
        g[j] += extra
        points += 1+extra
    return Board(board.colors,tuple(g)),points


def mirror(board):
    return Board(board.colors.translate(str.maketrans('AB','BA')),board.gaps)


def masked(board):
    pool = [c for c,g in zip(board.colors,board.gaps) if g<4]
    return pool.count('B')/len(pool)


def on_lives(lives, repetitions=4096):
    """All involuntary founders, matched maps, fresh draws of the controls."""
    hidden = []
    rows = []
    print('i, priority score, shuffled gaps, renumber priority, renumber plain, mirror')
    for i,(_, real, _) in enumerate(lives,1):
        board = real.start
        if 1 in board.gaps:
            hidden.append(masked(board))
        rng = random.Random(seed(i,'replay'))
        order = list(range(24))
        actual = feed(board,'B',12,True)[1]
        flipped = feed(mirror(board),'B',12,True)[1]
        shuffle = visible = plain = 0
        for _ in range(repetitions):
            shuffle += feed(board.shuffle(rng),'B',12,True)[1]
            rng.shuffle(order)
            visible += feed(board,'B',12,True,order)[1]
            plain += feed(board,'B',12,False,order)[1]
        row = (actual,shuffle/repetitions,visible/repetitions,plain/repetitions,flipped)
        rows.append(row)
        print(i,*(round(x,4) for x in row))
    print('overall',*map(mean,zip(*rows)))
    print('masked eligible maps, expected hits, chance all',len(hidden),sum(hidden),prod(hidden))


def sample(i):
    rng = random.Random(seed(i,'simulation'))
    c = list('AB'*12)
    rng.shuffle(c)
    original = Board(''.join(c),(0,)*24)
    first = feed(original,'A',20)[0]
    shuffled = first.shuffle(rng)
    uniform = Counter(t//4 for t in rng.sample(range(96),20))
    neutral = Board(original.colors,tuple(uniform[j] for j in range(24)))
    order = list(range(24))
    rng.shuffle(order)
    return first, shuffled, neutral, order


def synthetic(n=50000):
    sums = Counter()
    cues = Counter()
    losses = Counter()
    for i in range(n):
        first, shuffled, neutral, order = sample(i)
        pair = {}
        for arm, board in [('true',first), ('shuffled',shuffled),
                           ('reversed',mirror(first)), ('neutral',neutral)]:
            singles = [c for g,c in zip(board.gaps,board.colors) if g==1]
            if singles:
                cues[arm,'exists'] += 1
                cues[arm,'single_rate'] += singles.count('B')/len(singles)
                cues[arm,'masked'] += masked(board)
            regular = feed(board,'B',12,True)[1]
            priority = feed(board,'B',12,True,order)[1]
            plain = feed(board,'B',12,False,order)[1]
            pair[arm] = regular
            sums[arm,'regular'] += regular
            sums[arm,'priority'] += priority
            sums[arm,'plain'] += plain
            sums[arm,'delta'] += priority-plain
        losses['win' if pair['true']>pair['shuffled'] else
               'tie' if pair['true']==pair['shuffled'] else 'loss'] += 1
    print('n',n,'true vs shuffled',dict(losses))
    print('arm, boards with singles, B rate on random single, masked on same boards,',
          'score, randomized priority, randomized plain, delta')
    for arm in ('true','shuffled','reversed','neutral'):
        m = cues[arm,'exists']
        print(arm,m,cues[arm,'single_rate']/m,cues[arm,'masked']/m,
              *(sums[arm,k]/n for k in ['regular','priority','plain','delta']))


if __name__ == '__main__':
    if len(sys.argv)>1:
        on_lives(audit(Path(sys.argv[1]).resolve()))
    synthetic()
