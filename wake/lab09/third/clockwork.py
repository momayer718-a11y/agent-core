"""Six logical ticks. The observation engine sends dated packets at emission time."""
from itertools import product
from typing import NamedTuple

GATES = ('111111', '101010', '010101', '001100', '100001', '000000')
LABELS = ('ever', 'now')
TICKS = range(1, 7)


class Case(NamedTuple):
    x: int
    f: int
    l: int
    op: str
    d: int
    gate: str

    def key(self):
        return '/'.join(map(str, self))

    def group(self):
        return ('train', 'new_gate', 'new_delay', 'both')[2*int(self.d != 1) + int(self.gate not in GATES[:2])]


def cases(training):
    for args in product((0, 1), (1, 2), (1, 2, 3, 4), 'KLH', (1, 2, 3), GATES):
        case = Case(*args)
        if (case.group() == 'train') == training:
            yield case


def record(case, sent):
    """Only the ground truth and training generator call this packet simulator."""
    x, f, l, op, d, gate = case
    mid = recv = x
    due = {d: x}
    inputs = ''
    b = c = ''
    for t in TICKS:
        if t == f:
            mid = sent
        if t == l and op != 'K':
            mid = int(op == 'H')
        due[t+d] = mid
        if t not in due:
            inputs += '.'
        elif gate[t-1] == '0':
            inputs += '-'
        else:
            recv = due[t]
            inputs += str(recv)
        b += str(mid)
        c += str(recv)
    return dict(B=b, received=inputs, C=c)


def observe(case):
    treated = record(case, 1-case.x)
    sham = record(case, case.x)
    diff = ''.join('1' if u != v else '0' for u, v in zip(treated['C'], sham['C']))
    first = diff.find('1')+1 or None
    ever = '000000' if first is None else '0'*(first-1)+'1'*(7-first)
    return dict(actual=treated, suppressed=sham, cut=str(case.x)*6,
                truth=dict(ever=ever, now=diff), first=first)
