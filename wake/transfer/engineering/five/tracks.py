"""One-unit jobs at a single interlocked entrance. All timestamps are integers."""

from functools import lru_cache
from itertools import groupby, product

from bothgain import judge

LETTERS = "0123456789abcdef"
DELAY = {ch:int(ch,16)>>3 for ch in LETTERS}
ELAPSED = {ch:int(ch,16)&7 for ch in LETTERS}


def schedule(relative, priority, cost, choices):
    """Return one hex character per lane, hold bit then three duration bits."""
    offered = [q+h for q,h in zip(relative,choices,strict=True)]
    order = sorted(range(len(relative)),key=lambda i:(offered[i],priority[i]))
    finish = 0
    codes = [""]*len(order)
    for at,group in groupby(order,key=offered.__getitem__):
        block = list(group)
        finish = max(finish,at) + cost*int(len(block)>1)
        for i in block:
            finish += 1
            if not offered[i]<finish<=7:
                raise ValueError("work did not drain")
            codes[i] = LETTERS[8*choices[i]+finish-relative[i]]
    return tuple(codes)


def options(relative, priority, cost):
    return {c:schedule(relative,priority,cost,c)
            for c in product((0,1),repeat=len(relative))}


options = lru_cache(maxsize=128)(options)


def course(words, order, cost):
    distinct = []
    for offsets in zip(*words,strict=True):
        relative = tuple(map(int,offsets))
        distinct.append((relative,options(relative,order,cost)))
    return tuple(distinct)


course = lru_cache(maxsize=4096)(course)


def drive(actors, track, start, count, forced=None):
    """All actors decide before the entrance is consulted. No partial returns."""
    data = [[] for _ in actors]
    for j in range(count):
        t = start+j
        offsets,table = track[t%len(track)]
        arrivals = [16*t+q for q in offsets]
        actions = [person.choose(a) for person,a in zip(actors,arrivals)]
        if j==0 and forced is not None:
            actions[0] = forced
        result = table[tuple(actions)]
        for i,(person,a,ch) in enumerate(zip(actors,arrivals,result,strict=True)):
            data[i].append(ch)
            person.receive(a,a+actions[i],a+ELAPSED[ch])
    return tuple(map("".join,data))


def given(track, choices):
    n = len(choices[0])
    if not n:
        raise ValueError("empty action tape")
    by_round = (track[j%len(track)][1][row] for j,row in enumerate(zip(*choices,strict=True)))
    return tuple(map("".join, zip(*by_round,strict=True)))


def commands(row):
    return tuple(tuple(map(DELAY.get,tape)) for tape in row)


def stats(lane):
    times = list(map(ELAPSED.get,lane))
    return {"total":sum(times),"worst":max(times),"late":sum(x>3 for x in times)}


stats = lru_cache(maxsize=32768)(stats)


def compare(before, after):
    if len(before)!=len(after):
        raise ValueError("cohort changed")
    old = {str(i):stats(s) for i,s in enumerate(before)}
    new = {str(i):stats(s) for i,s in enumerate(after)}
    verdict = judge(old,new)
    kind = "".join("+" if k in verdict["better"] else "-" if k in verdict["harmed"]
                   else "=" for k in old)
    return kind,verdict["net"]


compare = lru_cache(maxsize=65536)(compare)


def turns(data,closed):
    left,right = commands(data)
    if any(a and b for a,b in zip(left,right)):
        return False
    order = [x for x,y in zip(left,right) if x or y]
    return (len(set(order))==2 and all(x!=y for x,y in zip(order,order[1:]))
            and (not closed or order[-1]!=order[0]))


def begins(a,b,channel):
    return next((i+1 for i,(x,y) in enumerate(zip(zip(*a),zip(*b)))
                 if any(channel[u]!=channel[v] for u,v in zip(x,y))),0)


def cyclic(actors,track,limit=256):
    """Only the residual state on a whole input-word boundary matters."""
    length = len(track)
    copies = tuple(x.copy() for x in actors)
    seen = {}
    history = []
    for j in range(limit+1):
        t = 12+j*length
        state = tuple(x.signature(t*16) for x in copies)
        if state in seen:
            mu = seen[state]
            n = j-mu
            period = tuple(map("".join,zip(*history[mu:],strict=True)))
            plain = given(track,((0,)*(length*n),)*2)
            status,net = compare(plain,period)
            return ".".join(map(str,(mu,n,int(turns(period,True)),status,net)))
        if j==limit:
            break
        seen[state] = j
        history.append(drive(copies,track,t,length))
    return "cut"


def phase_test(actual,plain,track,cost):
    # With a repeating input, shifts differing by one input period give
    # rotations of the entire workload. All three side metrics are invariant.
    actions = commands(actual)
    tags = ""
    for shift in range(len(track)):
        schedule = tuple(x[shift:]+x[:shift] for x in actions)
        alternative = given(track,schedule)
        label,net = compare(plain,alternative)
        if cost==0 and net>0:
            raise ValueError("zero-cost lower bound")
        tags += "H" if "-" in label else "N" if "=" in label else "J"
    return tags*(12//len(track))
