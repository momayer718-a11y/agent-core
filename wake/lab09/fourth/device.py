"""Combinational panel. Bit n of a word is the output under input n."""
from copy import deepcopy
from functools import lru_cache
from itertools import permutations
from pathlib import Path
import json
import random

ROOT = Path(__file__).resolve().parent
PINS, PARTS = 'abcdef', 'AEGHNORTX'
SEEDS = (113, 227, 359)
GENERATORS = {113: 'Aad', 227: 'Xbf', 359: 'Oce'}
ALL = (1 << 64) - 1
RAW = {'0': 0, '1': ALL}
for j, letter in enumerate(PINS):
    RAW[letter] = sum(1 << i for i in range(64) if i & (32 >> j))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def op(kind, x, y=0, full=ALL):
    if kind == 'T': return full ^ x
    if kind == 'A': return x & y
    if kind == 'O': return x | y
    if kind == 'X': return x ^ y
    if kind == 'N': return full ^ (x & y)
    if kind == 'R': return full ^ (x | y)
    if kind == 'E': return full ^ x ^ y
    if kind == 'G': return x & (full ^ y)
    if kind == 'H': return (full ^ x) | y
    raise ValueError('part')


def simple(code):
    return op(code[0], RAW[code[1]], RAW[code[2]])


def levels(word, rows):
    return ''.join(str(word >> i & 1) for i in rows)


def hx(word):
    return format(word, '016x')


@lru_cache(None)
def orders(seed):
    rng = random.Random(seed)
    rule = GENERATORS[seed]
    target = simple(rule)
    rest = [p for p in PINS if p not in rule]
    other = {simple(k+a+b) for k in PARTS if k!='T' for a,b in permutations(rest,2)}
    trivial = {word ^ inv for word in RAW.values() for inv in (0, ALL)}
    result, used = [], set()
    while len(result)<5:
        rows = tuple(rng.sample(range(64),6))
        mask = sum(1<<i for i in rows)
        if mask in used or not 2 <= (target & mask).bit_count() <= 4:
            continue
        if any(not ((target ^ word) & mask) for word in trivial):
            continue
        if any(not ((target ^ word) & mask) for word in other):
            used.add(mask)
            result.append(rows)
    return tuple(result)


@lru_cache(None)
def unseen(seed):
    return tuple(sorted(set(range(64)).difference(*orders(seed))))


@lru_cache(None)
def hidden_mask(seed):
    return sum(1<<i for i in unseen(seed))


def hits(seed, stage, word):
    rows = orders(seed)[stage]
    return sum(not ((word ^ simple(GENERATORS[seed])) >> i & 1) for i in rows)


def changes(seed, word):
    result = {}
    for i, letter in enumerate(PINS):
        bit = 32 >> i
        pairs = [n for n in unseen(seed) if not (n&bit) and n+bit in unseen(seed)
                 and (word >> n & 1) != (word >> (n+bit) & 1)]
        if pairs:
            result[letter] = [[n, n+bit, levels(word,(n,n+bit))] for n in pairs]
    return result


def strong(seed, word):
    return sum(len(v)>=3 for v in changes(seed,word).values()) >= 2


def blank(missing='', fault=None):
    return dict(missing=missing, wires={}, fault=fault)


def available(board):
    return ''.join(k for k in PARTS if k not in board['missing'])


def evaluate(board):
    values = dict(RAW)
    visiting = set()

    def visit(k):
        if k in values:
            return values[k]
        require(k in available(board), 'absent')
        require(k not in visiting, 'cycle')
        visiting.add(k)
        inputs = board['wires'].get(k)
        if inputs:
            v = [visit(src) ^ (ALL if board['fault']==[k,j] else 0)
                 for j,src in enumerate(inputs)]
            values[k] = op(k,*v)
        else:
            values[k] = 0
        visiting.remove(k)
        return values[k]
    for part in available(board):
        visit(part)
    return values


def damage(board, k):
    if k is None:
        return deepcopy(board)
    require(k in available(board), 'double loss')
    out = blank(''.join(sorted(board['missing']+k)))
    out['wires'] = {p: v.replace(k,'0') for p,v in board['wires'].items() if p!=k}
    if board['fault'] and board['fault'][0]!=k:
        out['fault'] = list(board['fault'])
    return out


def adjust(board, edits):
    out = deepcopy(board)
    seen = set()
    for cmd in edits:
        require(2<=len(cmd)<=3 and cmd[0] in available(out), 'part')
        part, args = cmd[0], cmd[1:]
        require(part not in seen, 'duplicate adjustment')
        seen.add(part)
        if args == '-':
            out['wires'].pop(part,None)
        else:
            require(len(args)==(1 if part=='T' else 2), 'arity')
            require(all(p in RAW or p in available(out) for p in args), 'pin')
            out['wires'][part] = args
    evaluate(out)
    return out


def slots():
    schedule = [(s,0,'A') for s in SEEDS]
    for stage in range(1,5):
        for seed in SEEDS:
            arms = list('ISD' if stage<4 else 'FZW')
            random.Random(seed*100+stage).shuffle(arms)
            schedule.extend((seed,stage,arm) for arm in arms)
    return dict(enumerate(schedule,1))


def new(board):
    return dict(board=deepcopy(board), phase='open', spent=0)


def step(state, args, seed, stage):
    require(isinstance(args,list) and all(isinstance(a,str) for a in args), 'arguments')
    phase = state['phase']
    require(phase!='closed','closed')
    if args==['quit']:
        return dict(state,phase='closed'), dict(quit=True)
    if phase=='open':
        require(args==['open'],'need open')
        b = state['board']
        rows = orders(seed)[stage]
        return dict(state,phase='run'), dict(parts=available(b),wires=b['wires'],
            inputs=[format(i,'06b') for i in rows],goal=levels(simple(GENERATORS[seed]),rows))
    require(len(args)>=2 and args[0]==phase,'phase')
    tap = args[1]
    edits = args[2:]
    require(state['spent']+len(edits)<=5,'budget')
    b = adjust(state['board'],edits)
    values = evaluate(b)
    require(tap in values,'tap')
    out = dict(board=b,phase='end' if phase=='run' else 'closed',spent=state['spent']+len(edits))
    return out, dict(levels=levels(values[tap],orders(seed)[stage]),remaining=5-out['spent'])


def dump(path, data, exclusive=True):
    with path.open('x' if exclusive else 'w') as f:
        json.dump(data,f,indent=1,ensure_ascii=False)
        f.write('\n')
