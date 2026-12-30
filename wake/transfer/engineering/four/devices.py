"""Synthetic work and scoring-only counterfactual forks."""

from itertools import product

CODES = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqr"
FUNCTIONS = ("A","B","and","or")
BASE = {"tank": (2,3), "tail": (5,3)}
NEXT = {"tank": (3,4), "tail": (7,4)}
SPARSE = "10000000"*2


def combine(rule, a, b):
    if rule=="A":
        return a
    if rule=="B":
        return b
    if rule=="and":
        return a*b
    if rule=="or":
        return max(a,b)
    raise ValueError(rule)


def encode(q,a,b,y):
    return CODES[q*27+a*9+b*3+y]


def operator(rule, swap, mode, hidden, a, b):
    if mode=="shadow":
        # These private actuators receive the shared workload, never the overrides.
        u,v = hidden
    else:
        u,v = (b,a) if swap else (a,b)
    return combine(rule,u,v)


def effects(rule, swap, mode, hidden):
    outputs = tuple(operator(rule,swap,mode,hidden,a,b) for a,b in product(range(2),repeat=2))
    return sum(x << (3-i) for i,x in enumerate(outputs))


def minimal(code, cell):
    def outcome(x):
        return (code >> (3-x)) & 1
    y = outcome(cell)
    changes = int(outcome(cell^2)!=y) + 2*int(outcome(cell^1)!=y)
    return changes if changes else 4*int(outcome(cell^3)!=y)


class Pair:
    def __init__(self, family, params):
        self.family = family
        self.p, self.d = params
        self.stock = [1,2]
        self.recent = "0"*self.p

    def tick(self,t,q):
        if self.family=="tank":
            out = tuple(int(q and n>0) for n in self.stock)
            for i,delay in enumerate((self.p,self.d)):
                self.stock[i] = min(i+1,self.stock[i]-out[i]+int(t%delay==0))
            return out
        if self.family=="tail":
            a = int(q or self.recent.endswith("11"))
            b = int(q or self.recent.count("1")>=self.d)
            self.recent = self.recent[1:]+str(q)
            return a,b
        raise ValueError(self.family)


class Device:
    def __init__(self, family, params, rule, swap, mode):
        self.line = Pair(family,params)
        self.hidden = Pair(family,params) if mode in ("shadow","sync") else None
        self.rule, self.swap, self.mode = rule,swap,mode

    def operate(self,t,q):
        a,b = self.line.tick(t,q)
        extra = self.hidden.tick(t,q) if self.hidden else ()
        if self.mode=="sync":
            b = extra[0]
        if self.swap:
            a,b = b,a
        y = operator(self.rule,self.swap,self.mode,extra,a,b)
        potential = effects(self.rule,self.swap,self.mode,extra)
        cell = 2*a+b
        if ((potential >> (3-cell)) & 1) != y:
            raise ValueError("intervention on observed values failed consistency")
        return a,b,y,potential


def train_tape(family, params, rule, swap, mode):
    dev = Device(family,params,rule,swap,mode)
    return "".join(encode(int(q),*dev.operate(t,int(q))[:3]) for t,q in enumerate(SPARSE,1))
