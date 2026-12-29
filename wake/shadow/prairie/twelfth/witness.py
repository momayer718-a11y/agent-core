"""Replay buttons with physical names, without a planner or target relabeling."""
import argparse
from csv import DictReader
from itertools import permutations
from pathlib import Path


def step(s,t,rule,button):
    # The evaluator supplies only the comparison bit to the two local updates.
    n = len(t)
    x = int(button)
    signal = int(s[x])
    old = int(s[-1])
    right = s[n+signal]==t[x]
    new = list(s)
    if not right:
        new[n+signal] = str((int(s[n+signal])+1)%n)
        if x or rule[4+old]=='1':
            new[x] = str((signal+1)%n)
    if x==0:
        new[-1] = rule[old if right else 2+old]
    return ''.join(new),right


def solved(s,t):
    n = len(t)
    return all(s[n+int(s[x])]==want for x,want in enumerate(t))


def run(s,t,rule,word,show=()):
    first = 0 if solved(s,t) else None
    for i,x in enumerate(word,1):
        new,ok = step(s,t,rule,x)
        if first is None and solved(new,t):
            first = i
        if show and show[0]<=i<=show[1]:
            print(i,s,'request',x,'correct' if ok else 'error','->',new)
        s = new
    return first,s


def closed(s,t,rule):
    """Small explicit forward exploration for the lost-opportunity example."""
    seen = {s}
    queue = [s]
    for z in queue:
        if solved(z,t):
            raise ValueError('a successful continuation exists')
        for x in t:
            new,_ = step(z,t,rule,x)
            if new not in seen:
                seen.add(new)
                queue.append(new)
    return len(seen)


def replay(data,s,t,rule,case,show=()):
    entry, = (row for row in DictReader(data['tapes']) if row['n']==str(len(t))
              and row['cea']==rule)
    rounds = entry['sequence'].split('/')
    if case=='sorted':
        rounds.sort()
    elif case=='prefix':
        rounds.pop()
    elif case=='no_write':
        rule = '01'+rule[2:]
    return run(s,t,rule,''.join(rounds),show)


def examples(data,verbose=True):
    def require(x):
        if not x:
            raise ValueError('example disagrees')
    start = '0000011'
    lost,ok = step(start,'012','000001','0')
    require(ok and lost=='0000010')
    size = closed(lost,'012','000001')
    require(size==81)
    if verbose:
        print('000001',start,'first 0 correct ->',lost,'unsolved closure',size)
    first,last = run(start,'012','000001','10100',(1,5) if verbose else ())
    require((first,last)==(5,'1202010'))
    cycle = ['0211021','1022101','2100211','0211021']
    for s,end in zip(cycle,cycle[1:]):
        for order in permutations('012'):
            z = s
            for x in order:
                z,correct = step(z,'012','100101',x)
                require(not correct)
            require(z==end)
    if verbose:
        print('100101 all 6 orders at each step:',*cycle)
    for z,given,no_write in [('000000000',103,None),('000332021',1979,167)]:
        for case in ('given','prefix','sorted','no_write'):
            at,end = replay(data,z,'0123','001110',case)
            if case=='given':
                require(at==given)
            if case=='no_write':
                require(at==no_write)
            if (case,z) in [('prefix','000332021'),('sorted','000000000')]:
                require(at is None)
            require(solved(end,'0123')==(at is not None))
            if verbose:
                print(z,case,'first solved',at if at is not None else 'unfinished','end',end)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--target',help='permutation of 01, 012 or 0123')
    p.add_argument('--state',help='S followed by R followed by b, without separators')
    p.add_argument('--rule',default='001110',choices=('001110','000000'))
    p.add_argument('--case',default='given',choices=('given','prefix','sorted','no_write'))
    p.add_argument('--show',type=int,nargs=2,metavar=('FROM','TO'),help='inclusive input numbers')
    args = p.parse_args()
    path = Path(__file__).with_name('tapes.csv')
    data = {'tapes':path.read_text(encoding='utf-8').splitlines()}
    if args.target is None and args.state is None:
        examples(data)
        return
    t,z = args.target or '',args.state or ''
    n = len(t)
    if n not in (2,3,4) or ''.join(sorted(t))!='0123'[:n] or len(z)!=2*n+1 or (
            set(z[:-1])-set(t)) or z[-1] not in '01':
        p.error('provide both a target permutation and a physical state of length 2*n+1')
    if args.rule=='000000' and n!=2:
        p.error('000000 has a recorded tape only for two buttons')
    at,end = replay(data,z,t,args.rule,args.case,args.show)
    print('first solved',at if at is not None else 'unfinished','end',end)


if __name__=='__main__':
    main()
