"""Concrete replays with real descending orders, including a longer spacing."""
from fractions import Fraction as Q
from time import process_time
from blocks import LEVELS, make_order, encode
from chute import trace, passage, write, LOADED

WORDS = {'edge': (11,)+(0,)*9, 'one_more': (12,)+(0,)*9,
         'shortest': (1,)+(2,)*5, 'paired': (2,)*7, 'bunched': (14,)+(0,)*6}


def census():
    yield ['name','word','gaps','dwell','level','period','net','low','high',
           'slip','exit','used','loss','full_loss']
    for name, word in WORDS.items():
        for long in (False, True):
            gaps = tuple(6 + long*(1+i%5) for i in range(len(word)+1))
            order = make_order(word, gaps)
            for dwell in (1, 6):
                rig = (*LOADED[:2], dwell)
                period = 2*order[0] + Q(len(order)+1,2) + len(order)*dwell + 6
                for level in LEVELS:
                    f = Q(level,100)
                    record = passage(trace(order, rig, f))
                    yield [name, encode(word), encode(gaps), dwell, level, period,
                           *record, record[-1]*f/4, record[3]*f/4]


if __name__ == '__main__':
    start = process_time()
    write('replay.csv', census())
    print('CPU seconds',process_time()-start)
