"""Two independent binary outputs. Each local transition uses at most one input."""
from itertools import product
import json

from split import compile_tables, explore


def step(i, policy, left, me, right):
    if me == '1':
        return '-' if left in 's1-' else None
    if me == '-':
        return '0'
    if i >= 2:
        if me == '0':
            return 'a' if left not in 's1-' else None
        if me == 'a':
            return 'u' if right not in 's1-' else None
        return '1'

    role, bridge, pre, post = policy
    outer, peer = (left, right) if i == 0 else (right, left)
    if me == '0':
        return 'a' if outer not in 's1-' else None
    if me in 'ab+t':
        pin = pre['ab'.index(me)] if me in 'ab' else post['+t'.index(me)]
        high = peer in ('+tycs' if pin == 'F' else 's1-')
        if high:
            if me in 'ab' or (role == 'W' and pin == 'F'):
                return None
            return 'c'
        if me == 'a' and len(pre) == 2:
            return 'b'
        return 'u' if me in 'ab' else ('t' if me == '+' else 'y')
    return {'u': '+', 'y': 's' if bridge == 'B' else 'g',
            's': '1', 'g': '1', 'c': '0'}[me]


def circuits():
    for n, roles, pre in product(range(3, 6), ['CW', 'WC'], ['FL', 'LF', 'F', 'L']):
        for bridges in ('BB', 'BG', 'GB', 'GG'):
            for post in product(['FL', 'LF'], repeat=2):
                policies = [(r, b, pre if r == 'C' else 'L', z)
                            for r, b, z in zip(roles, bridges, post)]
                letters = [('0ab' if len(p) == 2 else '0a')+'u+tyc'+('s' if b == 'B' else 'g')+'1-'
                           for _, b, p, _ in policies] + ['0au1-']*(n-2)
                tables = compile_tables(letters, policies, step)
                predict = bridges == 'BB' and post == ('FL', 'FL') and len(pre) == 2
                for dirty in (False, True):
                    yield dict(n=n, roles=roles, pre=pre, bridges=bridges, post=post,
                               dirty=dirty, predict=predict, **explore(letters, tables, dirty, 's1-'))


if __name__ == '__main__':
    for row in circuits():
        print(json.dumps(row, separators=(',', ':')))
